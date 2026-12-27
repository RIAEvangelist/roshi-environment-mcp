from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from environment_mcp.catalog import CatalogManager, load_bundled_catalog
from environment_mcp.config import ConfigStore
from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.db import RegistryDB
from environment_mcp.taxonomy import filter_plugins, normalize_plugin_taxonomy, summarize_catalog_facets
from environment_mcp.tracker import EnvironmentTracker


class CatalogTaxonomyAndSearchTests(unittest.TestCase):
    def test_bundled_catalog_has_clean_categories_jurisdictions_and_decoupled_audio(self) -> None:
        plugins = load_bundled_catalog()
        by_id = {p["id"]: p for p in plugins}

        # Consolidated clean categories (no fragmented Legal & Court Ops / eFiling duplicates)
        cats = {p["category"] for p in plugins}
        self.assertEqual(
            cats,
            {
                "AI & Models",
                "Audio & Voice",
                "Core Infrastructure",
                "Finance & Banking",
                "Legal & Courts",
                "Messaging & Evidence",
                "Mobility & Road Trip",
                "Social & Analytics",
                "System & Storage",
                "Veterans & Civic",
            },
        )

        # Standalone FTR vs Universal Transcription decoupling preserved
        ftr = by_id["roshi-ftr-mcp"]
        tr = by_id["roshi-transcription-mcp"]
        self.assertTrue(ftr.get("standalone"))
        self.assertTrue(tr.get("standalone"))
        self.assertIn("Courtroom Audio & FTR (.trm)", ftr["practice_areas"])
        self.assertIn("Google Recorder & Media", tr["practice_areas"])
        self.assertNotIn("Courtroom Audio & FTR (.trm)", tr["practice_areas"])

        # County/State/Federal scopes exist cleanly in bundled catalog
        self.assertIn("county", by_id["roshi-one-legal-mcp"]["jurisdiction_tiers"])
        self.assertIn("state", by_id["roshi-truefiling-mcp"]["jurisdiction_tiers"])
        self.assertIn("federal", by_id["roshi-va-mcp"]["jurisdiction_tiers"])
        assets_plugins = ROOT / "assets" / "plugins"
        for new_id in (
            "roshi-audio-sentiment-mcp",
            "roshi-food-ordering-mcp",
            "roshi-ev-charging-mcp",
            "roshi-vw-mcp",
        ):
            self.assertIn(new_id, by_id)
            self.assertEqual(by_id[new_id].get("install_profile"), "standard")
            self.assertTrue((assets_plugins / f"{new_id}.png").is_file(), f"Missing icon for {new_id}")

    def test_shared_filter_plugins_handles_practice_jurisdiction_scope_and_query(self) -> None:
        plugins = [
            {**p, **normalize_plugin_taxonomy(p), "installed": False, "needs_update": False, "daemon_online": False}
            for p in load_bundled_catalog()
        ]

        ca_legal = filter_plugins(
            plugins,
            category="Legal & Courts",
            practice_area="Court eFiling",
            jurisdiction_scope="state",
            jurisdiction="California",
        )
        ca_ids = {p["id"] for p in ca_legal}
        self.assertEqual(ca_ids, {"roshi-one-legal-mcp", "roshi-truefiling-mcp", "roshi-tyler-tech-mcp"})

        mi_res = filter_plugins(plugins, jurisdiction="Michigan")
        self.assertEqual([p["id"] for p in mi_res], ["roshi-truefiling-mcp"])

        sample_intl = {
            "id": "custom-intl-tool",
            "category": "Veterans & Civic",
            "jurisdiction_scope": "international",
            "jurisdiction_tiers": ["international"],
            "jurisdictions": ["International"],
        }
        intl_res = filter_plugins([*plugins, sample_intl], jurisdiction_scope="intl")
        self.assertEqual([p["id"] for p in intl_res], ["custom-intl-tool"])

        recorder_query = filter_plugins(plugins, query="Google Recorder")
        q_ids = {p["id"] for p in recorder_query}
        self.assertIn("roshi-recorder-mcp", q_ids)
        self.assertIn("roshi-transcription-mcp", q_ids)

        facets = summarize_catalog_facets([*plugins, sample_intl])
        self.assertIn("Legal & Courts", facets["categories"])
        self.assertIn("Court eFiling", facets["practice_areas"])
        self.assertEqual(facets["jurisdiction_scope_labels"]["international"], "International")
        self.assertGreaterEqual(facets["facet_counts"]["categories"]["Legal & Courts"], 4)

    def test_tracker_http_marketplace_filters_and_dashboard_controls(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ctx = EnvironmentDaemonContext(
                state_dir=root / "state",
                home_dir=root / "home",
                antigravity_plugins_dir=root / "home" / ".gemini" / "config" / "plugins",
            )
            ctx.config_store.update(
                repo_scan_dirs=[],
                announce_to_agent_board=False,
                register_with_server_manager=False,
            )
            # Simulate a stale SQLite cache entry with legacy/generic 'Community / GitHub' category
            ctx.db.upsert_catalog_plugin(
                "roshi-truefiling-mcp",
                {"id": "roshi-truefiling-mcp", "category": "Community / GitHub"},
                source_feed="github-riaevangelist",
                is_custom=False,
            )

            snap = ctx.tracker.get_snapshot(probe_daemons=False, compute_drift=False)
            self.assertIn("practice_areas", snap["summary"])
            self.assertIn("jurisdiction_tiers", snap["summary"])
            self.assertIn("jurisdictions", snap["summary"])
            self.assertIn("facet_counts", snap["summary"])

            server = create_http_server(ctx, host="127.0.0.1", port=0)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with opener.open(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                    self.assertIn('id="practice-select"', html)
                    self.assertIn('id="jurisdiction-scope-select"', html)
                    self.assertIn('id="jurisdiction-select"', html)
                    self.assertIn('id="market-result-count"', html)
                    self.assertIn('id="reset-filters-btn"', html)

                url = f"http://127.0.0.1:{port}/api/v1/marketplace?probe_daemons=0&category=Legal+%26+Courts&jurisdiction=Michigan"
                with opener.open(url, timeout=5) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(payload["count"], 1)
                    self.assertEqual([p["id"] for p in payload["plugins"]], ["roshi-truefiling-mcp"])

                url_natl = f"http://127.0.0.1:{port}/api/v1/marketplace?probe_daemons=0&jurisdiction_scope=federal"
                with opener.open(url_natl, timeout=5) as resp:
                    payload_fed = json.loads(resp.read().decode("utf-8"))
                    fed_ids = {p["id"] for p in payload_fed["plugins"]}
                    self.assertIn("roshi-va-mcp", fed_ids)
                    self.assertIn("roshi-ftr-mcp", fed_ids)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
