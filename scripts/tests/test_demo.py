import copy
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo
from demo_catalogue import build_dataset, digest, statistics

ANCHOR = datetime(2026, 12, 6, 11, 45, tzinfo=timezone.utc)

class CatalogueTest(unittest.TestCase):
    def test_catalogue_et_statuts(self):
        dataset = build_dataset(ANCHOR)
        stats = statistics(dataset)
        self.assertEqual((stats["produits"], stats["disponibles"], stats["faibles"], stats["ruptures"]), (25, 15, 5, 5))
        self.assertEqual(len({p["reference"] for p in dataset["produits"]}), 25)
        self.assertEqual(len(dataset["categories"]), 5)
        self.assertTrue(all(p["description"] and float(p["prix"]) > 0 for p in dataset["produits"]))

    def test_reproductibilite_et_chaine_de_stock(self):
        first = build_dataset(ANCHOR)
        self.assertEqual(first, build_dataset(ANCHOR))
        self.assertEqual(digest(first), digest(build_dataset(ANCHOR)))
        self.assertEqual(len(first["mouvements"]), 775)
        for p in first["produits"]:
            movements = [m for m in first["mouvements"] if m["reference"] == p["reference"]]
            balance = 0
            previous_date = None
            for m in movements:
                self.assertEqual(m["avant"], balance)
                self.assertEqual(abs(m["apres"] - m["avant"]), m["quantite"])
                self.assertGreater(m["quantite"], 0)
                self.assertGreaterEqual(m["apres"], 0)
                date = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
                self.assertLessEqual(date, ANCHOR)
                if previous_date:
                    self.assertGreaterEqual(date, previous_date)
                previous_date, balance = date, m["apres"]
            self.assertEqual(balance, p["quantite"])

    def test_pas_de_dates_futures_meme_a_minuit(self):
        for hour in (0, 1, 8, 9, 10, 17, 23):
            anchor = ANCHOR.replace(hour=hour, minute=0)
            dataset = build_dataset(anchor)
            self.assertEqual(len({m["date"][:10] for m in dataset["mouvements"]}), 14)
            self.assertTrue(all(datetime.fromisoformat(m["date"].replace("Z", "+00:00")) <= anchor for m in dataset["mouvements"]))

    def test_date_sans_fuseau_refusee(self):
        with self.assertRaises(ValueError):
            build_dataset(ANCHOR.replace(tzinfo=None))

class IsolationTest(unittest.TestCase):
    def config(self):
        labels = {"io.stockpilot.environment": "demonstration"}
        return {
            "name": demo.PROJECT,
            "services": {
                "postgres": {"networks": {"database": {}}, "labels": labels, "environment": {"POSTGRES_DB": demo.DATABASE, "POSTGRES_USER": demo.DB_USER,
                    "STOCKPILOT_ENVIRONMENT": "demonstration"},
                    "volumes": [{"type": "volume", "source": "postgres_data", "target": "/var/lib/postgresql/data", "volume": {}}]},
                "backend": {"networks": {"database": {}, "application": {}}, "labels": labels, "environment": {"DB_URL": "jdbc:postgresql://postgres:5432/stockpilot_demo", "SPRING_PROFILES_ACTIVE": "dev", "SERVER_SERVLET_SESSION_COOKIE_NAME": "STOCKPILOT_DEMO_SESSION"}},
                "frontend": {"networks": {"application": {}}, "labels": labels, "ports": [{"host_ip": "127.0.0.1", "published": "18081", "target": 8080}]},
            },
            "volumes": {"postgres_data": {"name": demo.PROJECT + "_postgres_data"}},
            "networks": {"database": {"name": demo.PROJECT + "_database", "internal": True},
                         "application": {"name": demo.PROJECT + "_application"}},
        }

    def test_cible_demo_valide(self):
        demo.validate_config(self.config())

    def test_validation_production_volume_partage_et_port_public_refuses(self):
        config = self.config()
        alterations = (
            lambda c: c.update(name="stockpilot-validation"),
            lambda c: c["volumes"]["postgres_data"].update(name="stockpilot-validation_postgres_data"),
            lambda c: c["services"]["postgres"]["environment"].update(POSTGRES_DB="gestion_stocks"),
            lambda c: c["services"]["backend"]["environment"].update(DB_URL="jdbc:postgresql://localhost:5432/gestion_stocks"),
            lambda c: c["services"]["frontend"]["ports"][0].update(host_ip="0.0.0.0"),
            lambda c: c["networks"]["database"].update(name="stockpilot-validation_database"),
            lambda c: c["networks"].update(production={"external": True}),
            lambda c: c["services"]["backend"].update(extra_hosts={"postgres": "host.docker.internal"}),
            lambda c: c["services"]["backend"]["environment"].update(SPRING_PROFILES_ACTIVE="prod"),
            lambda c: c["services"]["backend"]["environment"].update(SERVER_SERVLET_SESSION_COOKIE_NAME="JSESSIONID"),
        )
        for alteration in alterations:
            candidate = copy.deepcopy(config)
            alteration(candidate)
            with self.subTest(config=candidate), self.assertRaises(RuntimeError):
                demo.validate_config(candidate)

    @patch("demo.accounts")
    def test_catalogue_non_vide_sans_marqueur_ne_cree_aucun_compte(self, accounts):
        env = Mock()
        env.metadata.return_value = None
        env.sql.return_value = "1"
        with self.assertRaises(RuntimeError):
            demo.seed(env, ANCHOR)
        accounts.assert_not_called()

    def test_docker_distant_refuse_avant_tout_acces(self):
        env = demo.DemoEnvironment.__new__(demo.DemoEnvironment)
        env.environment = {"DOCKER_HOST": "ssh://serveur-distant"}
        env.run = Mock()
        with self.assertRaises(RuntimeError):
            env.preflight()
        env.run.assert_not_called()

    @patch("demo.accounts")
    def test_catalogue_change_refuse_avant_toute_ecriture(self, accounts):
        env = Mock()
        env.metadata.return_value = {"version": 1, "as_of": ANCHOR.isoformat(), "digest": "incompatible"}
        with self.assertRaises(RuntimeError):
            demo.seed(env)
        accounts.assert_not_called()
        env.sql.assert_not_called()

    @patch("demo.accounts")
    def test_nouvelle_date_ne_deplace_pas_les_donnees_existantes(self, accounts):
        env = Mock()
        dataset = build_dataset(ANCHOR)
        env.metadata.return_value = {"version": 1, "as_of": ANCHOR.isoformat(), "digest": digest(dataset)}
        with self.assertRaises(RuntimeError):
            demo.seed(env, ANCHOR.replace(day=5))
        accounts.assert_not_called()
        env.sql.assert_not_called()

if __name__ == "__main__":
    unittest.main()
