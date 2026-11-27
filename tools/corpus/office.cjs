const fs = require("node:fs");
const path = require("node:path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ImageRun, ShadingType, TableLayoutType, Footer, PageNumber,
} = require("docx");
const Presentation = require("pptxgenjs");
const [dest, scratch] = process.argv.slice(2);
if (!dest || !scratch) throw Error("usage: node office.cjs CORPUS_DIR SCRATCH_DIR");
const brand = "Contoso Power Systems · 가상 데이터";
const font = { ascii: "Malgun Gothic", hAnsi: "Malgun Gothic", eastAsia: "맑은 고딕" };
const p = (text, opts={}) => new Paragraph({ spacing:{after:150}, ...opts, children:[new TextRun({text,font})] });
const sub = text => p(text, {heading:HeadingLevel.HEADING_2});
function table(rows, widths, group) {
  function cell(text, size, header, span=1) {
    return new TableCell({width:{size,type:WidthType.DXA}, columnSpan:span,
      margins:{top:100,bottom:100,left:120,right:120},
      shading:{type:ShadingType.CLEAR,fill:header?"D9EAE7":"FFFFFF"},
      children:[new Paragraph({children:[new TextRun({text,font,bold:header,size:22})]})]});
  }
  const total=widths.reduce((x,y)=>x+y,0);
  return new Table({width:{size:total,type:WidthType.DXA},columnWidths:widths,layout:TableLayoutType.FIXED,
    rows:[...(group?[new TableRow({children:[cell(group,total,true,widths.length)]})]:[]),
      ...rows.map((row,i)=>new TableRow({cantSplit:true,children:row.map((t,j)=>cell(t,widths[j],i===0))}))]});
}
async function word(file, id, title, pages) {
  const children=[];
  pages.forEach(([heading,...blocks],i)=>{
    children.push(p(`${id}   |   ${brand}   |   p.${i+1}`,{pageBreakBefore:i>0}),p(heading,{heading:HeadingLevel.HEADING_1}),...blocks);
  });
  const doc=new Document({creator:"Contoso Power Systems",lastModifiedBy:"Contoso Power Systems",title,
    styles:{default:{document:{run:{font,size:24,color:"172F33"}}},paragraphStyles:[
      {id:"Heading1",name:"Heading 1",basedOn:"Normal",next:"Normal",quickFormat:true,run:{font,size:38,bold:true},paragraph:{outlineLevel:0,spacing:{before:160,after:260}}},
      {id:"Heading2",name:"Heading 2",basedOn:"Normal",next:"Normal",quickFormat:true,run:{font,size:28,bold:true,color:"245D57"},paragraph:{outlineLevel:1,spacing:{before:200,after:160}}}]},
    sections:[{properties:{page:{size:{width:11906,height:16838},margin:{top:1260,bottom:1260,left:1440,right:1440}}},
      footers:{default:new Footer({children:[new Paragraph({children:[new TextRun({text:`${brand}   |   `,font,size:18}),new TextRun({children:[PageNumber.CURRENT]})]})]})},children}]});
  await fs.promises.writeFile(file,await Packer.toBuffer(doc));
}
async function design(rev) {
  const isD=rev==="D";
  await word(path.join(dest,isD?"holdout":"source",`DG-LBL-01_${rev}.docx`),`DG-LBL-01 Rev.${rev}`,"견본 라벨 설계 기준",[
    ["견본 라벨 설계 기준",p("이 문서는 모의 설계 검토에서 견본 라벨의 판정과 변경 기록에 사용한다. 실제 제품의 전기적 설계에는 적용하지 않는다."),
      sub("§1.1 개정 이력"),table([["개정","변경 사항","상태"],["B","검토 기록 양식 정리","구판"],["C","인쇄 여백 및 대체 판단 표 도입",isD?"구판":"현행"],...(isD?[["D","표 4의 최소 여백을 변경함","현행"]]:[])],[1400,5350,2000])],
    ["§2.1 적용 범위",p("본 기준은 사내 전시·검수용 F42 견본 라벨과 그 인쇄판에 적용한다. 출고점검표에는 검사한 도면 개정과 시료 식별 정보를 남긴다."),
      sub("판정 순서"),p("도면의 승인 개정 확인 → 해당 개정의 BOM 조회 → 견본·대체 요건 대조 → 필요 시 변경요청 등록.")],
    ["§4.2 인쇄 여백",p("표 4는 재단선에서 인쇄 내용의 가장 바깥쪽까지의 거리 기준이다. 등호가 포함되므로 경계값도 허용한다."),
      sub("표 4 · 견본 라벨 인쇄 조건"),table([["대상","측정 위치","최소 인쇄 여백"],["F42 견본","재단선 안쪽 네 변",`≥ ${isD?8:6} mm`]], [2500,3250,3000],"인쇄판 확인 항목")],
    ["§5.3 대체 자재 허용",p("표 5의 조건을 모두 만족한 후보만 대체할 수 있다. 리드타임 단축은 제안 사유이며 품질 조건을 대체하지 않는다."),
      sub("표 5 · 동시 충족 요건"),table([["조건","허용 기준","확인 자료"],["규격군","원품과 동일한 F42","자재 원장"],["색상코드","원품과 동일한 BL","자재 원장"],["품질 확인","QA 샘플 1건 합격","대체 관계의 확인 결과"]],[2300,3400,3050])],
    ["§6.1 ECR 첨부 근거",p("요청자는 현행 기준서 조항과 대상 도면 Rev 및 BOM 행을 첨부한다. 변경 전후 품번과 사유를 제시하고, 승인자의 확인 없이는 등록 번호를 부여하지 않는다."),
      table([["구분","남길 기록"],["문서","문서 ID · 개정 · 조항 · 인쇄 쪽"],["기간계","도면 ID · 승인 Rev · BOM 행 · 변경 전후 자재"]],[2000,6750])]
  ]);
}
function deck(){
  const d=new Presentation();d.layout="LAYOUT_WIDE";d.author="Contoso Power Systems";d.company="Contoso Power Systems";d.title="도면 개정 및 BOM 읽기";d.lang="ko-KR";
  const paper="F5F3EB",ink="183A39",teal="126761",rust="A8412E";
  function txt(s,t,x,y,w,h,size,color=ink,bold=false){
    s.addText(t,{x,y,w,h,fontFace:"Malgun Gothic",fontSize:size,bold,color,margin:0,breakLine:false,valign:"mid",align:"left",lang:"ko-KR"});
  }
  function box(s,x,y,w,h,fill){s.addShape(d.ShapeType.rect,{x,y,w,h,line:{color:fill,transparency:100},fill:{color:fill}});}
  function base(n,dark=false){const s=d.addSlide();s.background={color:dark?ink:paper};txt(s,"PLM-GUIDE  /  Rev.A",0.65,0.38,7,0.42,15,dark?"B7DBD3":teal,true);
    txt(s,`${brand}     |     s.${n} / p.${n}`,0.65,6.8,12,0.35,12,dark?"D9EAE4":teal);return s;}
  let s=base(1,true);txt(s,"도면과 BOM 읽기",0.7,1.42,11.6,1,44,"FFFFFF",true);txt(s,"§1.0   설계 검토용 안내",0.72,2.65,11,0.55,23,"CDE9DF");
  [["01","승인 개정"],["02","개정별 BOM"],["03","행 단위 자재"]].forEach(([n,t],i)=>{const x=0.75+4.18*i;box(s,x,4,3.72,1.65,"23504D");txt(s,n,x+.2,4.12,1,0.4,18,"B2DED0",true);txt(s,t,x+.2,4.71,3.2,0.52,21,"FFFFFF",true);});
  s=base(2);txt(s,"§2.1   최신 승인 개정",0.65,1.02,12,0.85,36,ink,true);txt(s,"RELEASED 중 유효일이 가장 최근인 판을 선택한다.",0.68,2.02,12,0.6,23);
  [["01","상태 확인","DRAFT는 제외"],["02","유효일 대조","승인된 판끼리 비교"],["03","Rev 확정","선택한 Rev로 BOM 조회"]].forEach(([n,t,note],i)=>{const x=.7+4.15*i;box(s,x,3.35,3.72,2.18,i===0?"F0E0D7":"DAE9E2");txt(s,n,x+.2,3.52,1,.4,18,i===0?rust:teal,true);txt(s,t,x+.2,4.05,3.25,.52,22,ink,true);txt(s,note,x+.2,4.75,3.25,.5,16);});
  s=base(3);txt(s,"§3.1   BOM 행을 읽는 법",0.65,1.02,12,0.85,36,ink,true);txt(s,"같은 도면이라도 Rev가 다르면 품번과 수량을 다시 확인한다.",.68,2.03,12,.6,21);
  [["BOM 행","교체 대상의 위치"],["품번","자재 원장의 조회 키"],["수량","그 행에 사용되는 개수"]].forEach(([t,note],i)=>{const y=3.0+i*.95;box(s,.72,y,2.55,.76,teal);txt(s,t,.95,y+.07,2.05,.6,19,"FFFFFF",true);txt(s,note,3.55,y+.05,8.8,.65,20);});
  return d.writeFile({fileName:path.join(dest,"source","PLM-GUIDE_A.pptx")});
}
async function main(){
  await design("C");await design("D");
  await word(path.join(dest,"source","WI-READ_B_scan.docx"),"WI-READ Rev.B","견본 표식 확인 지침",[
    ["§1.0 견본 표식 확인 지침",p("검수자는 견본에 표시된 도형과 내부 코드를 원본 그림과 대조한다. 이미지가 흐리면 추측하지 않고 재검수한다.")],
    ["§2.2 표식 식별",sub("그림 1 · 검수용 스캔 표식"),new Paragraph({children:[new ImageRun({type:"png",data:fs.readFileSync(path.join(scratch,"mark.png")),transformation:{width:480,height:245},altText:{title:"검수용 표식",description:"스캔한 삼각형 견본",name:"표식 그림"}})]})],
    ["§3.1 검수 기록",p("확인란 R-2에 원본 그림과 대조한 결과를 기록한다. 판독할 수 없으면 확인 보류로 남긴다."),table([["확인란","점검 자료"],["R-2","원본의 그림 1과 수검 견본"]],[2350,6400])]
  ]);
  await word(path.join(scratch,"ARCHIVE_A.docx"),"ARCHIVE Rev.A","구형 보관 지침",[
    ["§1.0 구형 보관 지침",p("이 문서는 종료된 견본 검토 자료의 보관 코드를 확인할 때 사용한다.")],
    ["§L.1 보관 분류",sub("표 L1 · 보관함 매핑"),table([["자료 유형","보관코드"],["종결 견본 검토 기록","ARC-7"]],[4700,4050]),p("ARCHIVE Rev.A §L.1 · 인쇄 p.2")]
  ]);
  await deck();
}
main().catch(e=>{console.error(e);process.exitCode=1;});
