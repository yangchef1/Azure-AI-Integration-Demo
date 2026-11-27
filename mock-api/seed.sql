PRAGMA foreign_keys=ON;
CREATE TABLE materials(id TEXT PRIMARY KEY, name TEXT NOT NULL, spec_family TEXT NOT NULL, color_code TEXT NOT NULL, lead_days INTEGER NOT NULL);
INSERT INTO materials VALUES
 ('MAT-110','견본 라벨 원품','F42','BL',18),('MAT-111','견본 라벨 대체품','F42','BL',7),
 ('MAT-112','다른 색상 견본','F42','RD',4),('MAT-310','라벨 받침지','P10','WH',5),
 ('MAT-311','대체 받침지','P10','WH',3),('MAT-320','견본 봉투','E12','WH',6),
 ('MAT-330','보관 칸막이','S10','GR',8),('MAT-340','시료 카드','K11','WH',2);
CREATE TABLE material_alternates(base_id TEXT REFERENCES materials(id), alt_id TEXT REFERENCES materials(id), qa_result TEXT, passed_samples INTEGER, PRIMARY KEY(base_id,alt_id));
INSERT INTO material_alternates VALUES ('MAT-110','MAT-111','PASS',1),('MAT-110','MAT-112','PENDING',0),('MAT-310','MAT-311','PASS',1);
CREATE TABLE drawing_revisions(drawing_id TEXT,rev TEXT,state TEXT,effective_on TEXT,product_family TEXT,PRIMARY KEY(drawing_id,rev));
INSERT INTO drawing_revisions VALUES ('DR-410','B','RELEASED','2026-01-10','라벨'),('DR-410','C','RELEASED','2026-03-01','라벨'),
 ('DR-410','D','DRAFT',NULL,'라벨'),('DR-420','A','RELEASED','2026-01-05','보관'),('DR-420','B','RELEASED','2026-04-01','보관');
CREATE TABLE bom_lines(drawing_id TEXT,rev TEXT,line_no INTEGER,material_id TEXT REFERENCES materials(id),qty INTEGER,PRIMARY KEY(drawing_id,rev,line_no),FOREIGN KEY(drawing_id,rev) REFERENCES drawing_revisions);
INSERT INTO bom_lines VALUES ('DR-410','B',10,'MAT-110',1),('DR-410','B',20,'MAT-310',1),('DR-410','C',10,'MAT-110',2),('DR-410','C',20,'MAT-310',1),
 ('DR-410','D',10,'MAT-110',2),('DR-420','A',10,'MAT-320',1),('DR-420','A',20,'MAT-330',1),('DR-420','B',10,'MAT-320',1),('DR-420','B',20,'MAT-340',1);
