"""Offline contracts. These tests never represent agent, Azure evaluator, or Prompt Shields runs."""
import contextlib
import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ("ingestion","agents","notebooks","evals","ops")]
import baseline
import batch as ev
import configure
import legacy_client as legacy
import revision
import search_pipeline as search
import shields


class SearchContracts(unittest.TestCase):
    def setUp(self):
        self.items=baseline.batch()
        self.cells=json.loads((ROOT/"data"/"manifests"/"checklist-rows.json").read_text(encoding="utf-8"))
        self.chunks=[]
        sample={("D01C",3):"표 4 ≥ 6 mm",("D02",2):"F42 42.0 ± 0.5 mm",("D02",3):"0.1 mm",
                ("D04",2):"그림 1 T7 표식",("D03",2):"\n".join(f"{r['id']} {r['item']} {r['requirement']}" for r in self.cells)}
        for row,p in self.items:
            if row["route"]=="layout":
                for page in range(1,row["pages"]+1):
                    self.chunks.append({"chunk_id":f"{row['id']}-{page}","doc_id":row["id"],"revision":row["revision"],
                        "input_hash":row["input_sha256"],"source_name":p.name,"page_print":page,
                        "source_uri":"https://unit.blob.core.windows.net/active-layout/"+p.name,"content":sample.get((row["id"],page),"fixture")})

    def test_contract_layout_billing_and_knowledge_sources(self):
        defs=search.definitions("/subscriptions/example/storage","unit")
        layout=defs["skillsets"]
        self.assertEqual(layout["cognitiveServices"],{"@odata.type":"#Microsoft.Azure.Search.AIServicesByIdentity","subdomainUrl":"https://unit.services.ai.azure.com"})
        self.assertEqual(layout["skills"][0]["outputFormat"],"text")
        self.assertEqual(layout["skills"][0]["extractionOptions"],["locationMetadata"])
        self.assertEqual({x["name"] for x in defs["knowledgebases"]["knowledgeSources"]},{search.LAYOUT,search.SIMPLE})
        self.assertEqual(defs["blob-ks"]["azureBlobParameters"]["ingestionParameters"]["contentExtractionMode"],"minimal")
        self.assertTrue(defs["indexers"]["parameters"]["configuration"]["allowSkillsetToReadFileData"])

    def test_annotations_and_exact_cell_associations(self):
        patches=search.annotate(self.chunks,self.items,self.cells)
        self.assertEqual(len(patches),14)
        p=next(p for p in patches if p["chunk_id"]=="D03-2")
        self.assertEqual(p["sheet"],"출고점검")
        self.assertIn("출고점검!A8:D8",p["cell_evidence"])
        self.assertIn("O01 포장 사진 권장",p["cell_evidence"])

    def test_bad_ocr_missing_pages_stale_hash_and_row_drift_block_publication(self):
        for key,field,value in (("D01C-3","content","6"),("D02-2","content","42 ± 5 mm"),("D02-2","content","142.0 ± 0.5 mm"),
                ("D04-2","content","그림 1 XT7 모의 표식"),
                ("D04-2","content","표식 누락"),("D01C-1","input_hash","obsolete"),
                ("D03-2","content","M01 도면 Rev 대조 권장"),("D02-1","source_uri","https://unit.blob.core.windows.net/quarantine/test")):
            with self.subTest(key=key,field=field):
                broken=deepcopy(self.chunks)
                next(r for r in broken if r["chunk_id"]==key)[field]=value
                with self.assertRaises(ValueError):
                    search.annotate(broken,self.items,self.cells)
        with self.assertRaisesRegex(ValueError,"Missing physical pages"):
            search.annotate(self.chunks[:-1],self.items,self.cells)

    def test_revision_is_single_document_and_reversible(self):
        c,d,(src,sp),(dst,dp)=revision.transition("C","D")
        self.assertEqual(len(c),len(d))
        self.assertEqual((src["id"],dst["id"]),("D01C","D01D"))
        self.assertNotIn("D08",{r["id"] for r,_ in d})
        self.assertEqual(revision.transition("D","C")[3][0]["input_sha256"],src["input_sha256"])
        self.assertEqual(len(revision.checked_keys(self.chunks,src,sp.name)),5)
        with self.assertRaises(ValueError):
            revision.checked_keys(self.chunks,{**src,"revision":"D"},sp.name)
        with patch.object(revision,"deployment",side_effect=AssertionError("unexpected cloud call")):
            with self.assertRaisesRegex(ValueError,"Missing reviewed baseline proof"):
                revision.execute("C","D",[],"replace-D01C-with-D01D")

    def test_denied_input_stops_before_search_or_foundry(self):
        blocked=PermissionError("blocked Blob path")
        for module,argv in ((search,["search_pipeline.py","publish"]),(configure,["configure.py","toolbox"])):
            with patch.object(sys,"argv",argv),patch.object(module,"deployment",return_value=({}, {}, None)), \
                    patch.object(module,"check_or_upload",side_effect=blocked),patch.object(module,"Search",side_effect=AssertionError("premature Search call")):
                with self.assertRaises(PermissionError):
                    module.main()


class AgentContracts(unittest.TestCase):
    def test_surface_and_sdk_wire_format(self):
        ident=str(uuid4())
        rid=f"/subscriptions/{ident}/resourceGroups/rg-cpsrag-demo/providers/Microsoft.CognitiveServices/accounts/unit/projects/design"
        t,a,c=configure.contract("https://unit.services.ai.azure.com/api/projects/design",rid,"unit-search","https://unit.azure-api.net",ident)
        wire=[x.as_dict() for x in t]
        self.assertEqual([x["type"] for x in wire],["mcp","mcp","mcp","openapi"])
        self.assertEqual([(x["server_label"],x["require_approval"]) for x in wire[:3]],[("iq","never"),("plm_read","never"),("plm_write","always")])
        self.assertEqual(a.as_dict()["tools"][0]["require_approval"]["always"]["tool_names"],[configure.WRITER])
        self.assertEqual(c["erp_arm"]["properties"]["authType"],"ProjectManagedIdentity")
        self.assertTrue(all(set(m)=={"get"} for m in wire[3]["openapi"]["spec"]["paths"].values()))
        surface=[{"name":n,"_meta":{"tool_configuration":{"require_approval":"never"}}} for n in configure.READERS]
        write={"name":configure.WRITER,"_meta":{"tool_configuration":{"require_approval":"always"}}}
        configure.verify_surface(surface+[write])
        for broken in (surface,surface+[write,write],surface+[{"name":configure.WRITER}],
                       surface+[{"name":configure.WRITER,"_meta":{"tool_configuration":{"require_approval":"never"}}}]):
            with self.assertRaises(ValueError):
                configure.verify_surface(broken)

    def test_notebook_offline_no_service_or_approval(self):
        nb=json.loads((ROOT/"notebooks"/"legacy_call.ipynb").read_text(encoding="utf-8"))
        self.assertEqual((nb["nbformat"],nb["nbformat_minor"]),(4,5))
        self.assertEqual(len({c["id"] for c in nb["cells"]}),len(nb["cells"]))
        with patch.object(legacy,"settings",side_effect=AssertionError("unexpected credential")),contextlib.redirect_stdout(io.StringIO()):
            ns={}
            for cell in nb["cells"]:
                if cell["cell_type"]=="code":
                    self.assertEqual(cell["outputs"],[])
                    self.assertIsNone(cell["execution_count"])
                    exec(compile("".join(cell["source"]),cell["id"],"exec"),ns)
        self.assertIsNone(ns["session"])

    def test_legacy_denial_and_missing_delegate_never_register(self):
        session=legacy.LegacySession.__new__(legacy.LegacySession)
        session.cfg={}; session.slot="A"; session.client=MagicMock(); session.conversation="local-test"; session.pending=None
        data={"request_id":str(uuid4()),"drawing_id":"DR-410","rev":"C","line_no":10,"from_id":"MAT-110","to_id":"MAT-111",
              "reason":"견본 검토","evidence_ref":"DG-LBL-01 Rev.C §5.3 p.4"}
        pending=SimpleNamespace(type="mcp_approval_request",id="local-only",name=configure.WRITER,arguments=json.dumps(data))
        response=SimpleNamespace(output=[pending])
        session.client.responses.create.return_value=SimpleNamespace(output=[])
        with patch("builtins.input",return_value=""),patch.object(legacy.requests,"post",side_effect=AssertionError("unexpected write")),contextlib.redirect_stdout(io.StringIO()):
            session._capture(response);session.review()
        args=session.client.responses.create.call_args.kwargs
        self.assertEqual(args["conversation"],"local-test")
        self.assertIs(args["input"][0]["approve"],False)
        session.client.reset_mock()
        with patch("builtins.input",return_value="승인 "+data["request_id"]),patch.object(legacy.requests,"post",side_effect=AssertionError("unexpected write")),contextlib.redirect_stdout(io.StringIO()):
            session._capture(response)
            with self.assertRaisesRegex(ValueError,"reviewer client"):
                session.review()
        session.client.responses.create.assert_not_called()
        with self.assertRaises(ValueError):
            legacy.normalize_change({**data,"approved":True})

    def test_guardrail_clone_is_strictly_additive(self):
        old={"properties":{"mode":"Blocking","contentFilters":[{"name":"Jailbreak","source":"Prompt","enabled":True,"blocking":True,"action":"NONE"}]}}
        new=deepcopy(old);new["properties"]["basePolicyName"]=shields.BASE
        new["properties"]["contentFilters"].append({"name":"Indirect Attack","source":"Prompt","enabled":True,"blocking":True})
        self.assertEqual(shields.check_clone(old,new),(1,2))
        new["properties"]["contentFilters"][0]["blocking"]=False
        with self.assertRaises(ValueError):
            shields.check_clone(old,new)


class EvaluationContracts(unittest.TestCase):
    def test_no_traces_no_scores_or_cloud_submit(self):
        qs=ev.dataset()
        self.assertEqual(len(qs),25)
        for slot in ev.AGENTS:
            report=ev.overview(qs,{},slot)
            self.assertEqual(report["observed"],0)
            self.assertEqual(report["correct_reviewed"],"N/A")
            self.assertIsNone(report["p95_s"])
            with patch.object(ev,"deployment",side_effect=AssertionError("premature cloud call")),self.assertRaisesRegex(ValueError,"25"):
                ev.submit(slot,qs,{})

    def test_only_proven_100_percent_route(self):
        def endpoint(*rules):
            return SimpleNamespace(agent_endpoint=SimpleNamespace(version_selector=SimpleNamespace(
                version_selection_rules=[SimpleNamespace(agent_version=v,traffic_percentage=r) for v,r in rules])))
        ev.check_route(endpoint(("1",100)),"1")
        for item in (endpoint(),endpoint(("2",100)),endpoint(("1",50),("2",50))):
            with self.assertRaises(ValueError):
                ev.check_route(item,"1")

    def test_grading_records_require_valid_phase_unique_provenance_and_real_human_evidence(self):
        qs=ev.dataset()
        g=qs[0]
        obs={"id":g["id"],"agent":"A","phase":g["phase"],"query":g["query"],"response":"unit test only","origin":"live-agent",
             "response_id":"unit","version_checked":"1","elapsed_s":1.2,"tool_events":[]}
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/"unit.jsonl"
            def records(*rows):
                file.write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8")
                return ev.records([file],qs)
            self.assertEqual(ev.overview(qs,records(obs),"A")["required_tool_coverage"],"0/1")
            for invalid in ((obs,obs),({**obs,"response_id":None},),({**obs,"phase":"D"},),
                            ({**obs,"id":"G21","query":qs[20]["query"],"origin":"human-trace","phase":"human-trace"},),
                            ({**obs,"tool_events":[{"type":"mcp_call","name":"plm_write.createEcr","status":"completed"}]},)):
                with self.assertRaises(ValueError):
                    records(*invalid)
        self.assertIsNone(ev.tool_id("foreign.createEcr"))
