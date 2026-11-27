import secrets
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient

import app
from store import Catalog, Rejected, record, register


class MockContract(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = sqlite3.connect(str(Path(self.tmp.name) / "fixture.sqlite"))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(Path(__file__).with_name("seed.sql").read_text(encoding="utf-8"))
        self.db.executescript(Path(__file__).with_name("state.sql").read_text(encoding="utf-8"))
        self.addCleanup(self.db.close)
        self.change = {"request_id":str(uuid4()),"drawing_id":"DR-410","rev":"C","line_no":10,
                       "from_id":"MAT-110","to_id":"MAT-111","evidence_ref":"DG-LBL-01 Rev.C §5.3 p.4",
                       "reason":"견본 납기 11일 단축"}

    def test_public_boundary(self):
        client = TestClient(app.app)
        self.assertEqual(client.get("/health").json(), {"status":"ok"})
        self.assertEqual(client.get("/erp/materials/MAT-110").status_code, 401)
        self.assertEqual(client.post("/plm/ecrs",json=self.change).status_code, 401)
        self.assertEqual(client.get("/openapi.json").status_code, 404)

    def test_seed(self):
        for t, n in (("materials",8),("drawing_revisions",5),("bom_lines",9),("material_alternates",3),("ecrs",1)):
            self.assertEqual(self.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0], n)

    def test_reference_catalog_is_read_only_and_contains_no_approval_state(self):
        cat = Catalog()
        self.assertEqual([r["material_id"] for r in app.bom("DR-410","C",cat)],["MAT-110","MAT-310"])
        self.assertEqual(app.material("MAT-110",cat)["lead_days"],18)
        with self.assertRaises(sqlite3.OperationalError):
            cat.run(lambda db:db.execute("DELETE FROM materials"))
        with self.assertRaises(sqlite3.OperationalError):
            cat.run(lambda db:db.execute("SELECT * FROM ecrs"))

    def test_denied_and_idempotent(self):
        with self.assertRaises(Rejected):
            register(self.db,self.change)
        # A local unit-test decision, not a live user approval.
        actor = secrets.token_hex(10)
        record(self.db,self.change["request_id"],self.change,False,actor)
        with self.assertRaises(Rejected):
            register(self.db,self.change)
        self.change["request_id"] = str(uuid4())
        record(self.db,self.change["request_id"],self.change,True,actor)
        with self.assertRaises(Rejected):
            register(self.db,{**self.change,"reason":"내용 변경"})
        first = register(self.db,self.change)
        self.assertEqual(first["ecr_no"],"ECR-DEMO-0002")
        self.assertEqual(register(self.db,self.change),first)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ecrs").fetchone()[0],2)

    def test_expired_and_stale(self):
        for rev, alt, expire in (("D","MAT-111",False),("C","MAT-112",False),("C","MAT-111",True)):
            data={**self.change,"request_id":str(uuid4()),"rev":rev,"to_id":alt}
            record(self.db,data["request_id"],data,True,"unit-test-only")
            if expire:
                self.db.execute("UPDATE approval_decisions SET expires=0 WHERE pending_id=?",(data["request_id"],))
            with self.assertRaises(Rejected):
                register(self.db,data)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ecrs").fetchone()[0],1)

    def test_tool_surface(self):
        for name, expected in (("ERP",{"getMaterial","getAlternates"}),("PLM",{"getDrawingRevisions","getBom","getEcr","createEcr"})):
            operations=[op for methods in app.specification(name)["paths"].values() for op in methods.values()]
            self.assertEqual({op["operationId"] for op in operations},expected)
            self.assertFalse(any(p["in"]=="header" for op in operations for p in op["parameters"]))
