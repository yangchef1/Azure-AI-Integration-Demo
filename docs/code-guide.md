# 코드 인계 가이드 — 새 RG에서 재현하는 명령

아래는 **Windows PowerShell, 저장소 루트, 단계별 실행** 기준이다. 명령을 통째로 실행하지 않는다. `render`, 로컬 테스트, `inspect`(대상이 로컬인 경우)와 **리소스/데이터를 변경하는** `apply`, `upload`, `publish`, `capture`, `submit-kc`를 분리했다. 이번 문서 작성에서 새 Azure RG를 생성하거나 명령의 클라우드 구간을 실행하지 않았다.

| 구현이 필요한 이유 | 진입점 | 포털로 돌아가서 확인할 곳 |
|---|---|---|
| KC 마법사 밖의 Layout·키 없는 과금·실제 페이지/행 검증 | [search_pipeline.py](../ingestion/search_pipeline.py), [baseline.py](../ingestion/baseline.py) | Search `Indexers / Skillsets / Indexes / Knowledge bases` |
| 실제 구형 파일 변환, 스캔 페이지 rasterize 및 검증 | [생성기](../tools/corpus/), [manifest](../data/manifests/documents.json) | Storage `Containers`의 입력 파일·metadata |
| 기간계 REST·승인·SQLite, 이미지 생성 | [목업](../mock-api/), [gateway/main.bicep](../gateway/main.bicep) | ACA revision, ACR digest, APIM MCP `Tools` |
| 정확한 7개 도구·승인 검증, MAF 런타임/이미지 | [configure.py](../agents/configure.py), [server.py](../agents/hosted-b/server.py) | `Build → Tools → Toolboxes`, `Build → Agents` |
| 사용자 승인 왕복, C/D 분리, 기수집 trace의 재채점/롤백 | [노트북](../notebooks/legacy_call.ipynb), [batch.py](../evals/batch.py), [revision.py](../ingestion/revision.py) | `Traces`, `Evaluations`, `Execution history` |

### 1. 원본과 작업 환경을 분리한다 (로컬)

**중요:** 원본 `infra/main.bicep`는 `rg-${environmentName}-demo`를 생성한다. `Deploy-StageA.ps1`과 여러 Python/검증 도구는 의도적으로 `cpsrag` 및 `rg-cpsrag-demo`에 고정돼 있다. **`azd env new`만 해서는 바뀌지 않는다.** 원본에서 `azd up`, `azd provision`, `Deploy-StageA.ps1 -Mode Apply`를 실행하지 않는다. 여기서는 §2의 **RG 스코프** 템플릿을 사용한다.

1. 원본과 다른 디렉터리에 **깨끗한 복사본**을 준비한다. 예: `C:\Projects\rplab01-repro-src`. 소스·문서·합성 데이터만 복사하고 `.azure`, `.env*`, `.venv*`, 자격·로그·trace, `node_modules`는 가져오지 않는다. 아래 블록은 이 복사본에만 실행하며 원본은 그대로 둔다.
2. 기본 프로필은 **USD 46 / 48시간 / KC Global Standard**에 승인받았을 때의 예다. 다른 통화·상한·모델이면 다음 검증기의 예산·SKU 기대값과 견적부터 별도 검토한다. 정책상 사설 수집이 필요하면 원본 견적으로 착수하지 않는다.

```powershell
$ErrorActionPreference = 'Stop'
$Prefix = 'rplab01'                         # 승인받은 별도 이름으로 변경
$Rg = "rg-$Prefix-repro"
$Root = (Get-Location).Path
if ($Prefix -cnotmatch '^[a-z][a-z0-9]{2,7}$' -or $Prefix -eq 'cpsrag' -or
    (Split-Path $Root -Leaf) -ne "$Prefix-repro-src" -or
    (Test-Path -LiteralPath '.azure') -or -not (Test-Path 'infra\foundation.bicep')) {
    throw '새 repro 복사본과 빈 환경에서만 시작하세요.'
}
$files = @('infra\main.bicep','infra\Deploy-StageA.ps1','infra\Test-StageA.ps1',
  'ingestion\baseline.py','ingestion\search_pipeline.py','agents\configure.py',
  'agents\gateway_connections.py','ops\shields.py','notebooks\legacy_client.py','tests\test_delivery.py')
$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($rel in $files) {
    $file = (Resolve-Path -LiteralPath (Join-Path $Root $rel)).Path
    $old = [IO.File]::ReadAllText($file)
    $new = $old.Replace('rg-cpsrag-demo',$Rg).Replace('cpsrag',$Prefix).
        Replace('rg-$envName-demo','rg-$envName-repro').
        Replace('rg-${environmentName}-demo','rg-${environmentName}-repro')
    if ($new -ceq $old) { throw "대상 규칙이 달라졌습니다: $rel. 수동 검토하세요." }
    [IO.File]::WriteAllText($file,$new,$utf8)
}
```

이 치환은 **대상 allowlist를 새 하나의 RG로 이동**한다. 구독·리전·태그·만료·endpoint·hash 검사를 삭제하지 않는다. `design`, `design-chat`, `cps-plm-*` 같은 **프로젝트/서비스 내부 이름**은 유지한다. 연결될 Storage 이름은 `st<prefix><10자 suffix>`, Foundry는 `ai-<prefix>-<suffix 앞 7자>`다. 기반 템플릿이 이 규칙으로 이름을 만든다. 개별 포털 폼에서 다른 규칙으로 이름을 지었다면 **엄격한 새 이름 매핑**을 먼저 구현/검토하며 검사를 끄지 않는다. 원본 `cpsragh6dgcod…` 값을 전달하면 안 된다.

```powershell
function NativeOK { if ($LASTEXITCODE -ne 0) { throw "명령 실패: exit $LASTEXITCODE. 다음 단계로 진행하지 마세요." } }
py -3.12 -m venv .venv; NativeOK
$Py = (Resolve-Path '.venv\Scripts\python.exe').Path
& $Py -m pip install -r requirements-operator.txt; NativeOK
py -3.12 -m venv .venv-maf; NativeOK
$Maf = (Resolve-Path '.venv-maf\Scripts\python.exe').Path
& $Maf -m pip install -r agents\hosted-b\requirements.txt; NativeOK
& $Maf -m pip check; NativeOK
& $Py -X utf8 ingestion\baseline.py verify-local; NativeOK
& $Py -X utf8 ingestion\search_pipeline.py render; NativeOK
& $Py -X utf8 agents\configure.py render; NativeOK
& $Py -X utf8 evals\batch.py validate; NativeOK
& $Py -X utf8 -m unittest discover -s tests -p test_delivery.py; NativeOK
Push-Location 'agents\hosted-b'
try { & $Maf -X utf8 -m unittest -v test_host; NativeOK } finally { Pop-Location }
```

`render` 예시는 **예시 URL·GUID**이므로 그대로 PUT하지 않는다. 원본에서 검증한 시험은 통합 12 + MAF 3 + 목업 6 = **21개**로, 에이전트 평가 50행과 다르다. `az`, Bicep, `azd` 및 Foundry CLI 확장은 호환 버전 사용(`azd ai connection create --help`; 원본 성공 버전 1.39.1). Jupyter에는 운영자 환경을 커널로 선택한다.

### 2. 기반 — 포털에서 이미 만들었으면 다시 배포하지 않는다

`§1`의 로컬 복사본에서 시작한다. `$Sub`는 반드시 **운영자가 승인받은 구독 ID**이고 CLI 활성 구독과 일치해야 한다. 아래 변수는 다음 블록에도 쓰이므로 한 PowerShell 세션을 유지한다.

```powershell
$Sub = (Read-Host '승인된 구독 ID').Trim()
$active = az account show --query id -o tsv --only-show-errors; NativeOK
if (-not ($Sub -as [guid]) -or $active -ne $Sub) { throw '활성/승인 구독 불일치' }
$env:AZD_CONFIG_DIR = Join-Path $Root '.azure\azd-cli-config'
azd config set auth.useAzCliAuth true; NativeOK
azd env new $Prefix --subscription $Sub --location koreacentral --no-prompt; NativeOK
$exists = az group exists -n $Rg --subscription $Sub -o tsv; NativeOK
```

- **포털 §1에서 기반을 이미 만든 경우:** 새 RG의 태그·위치를 직접 대조하고 아래 **신규 RG/기반 생성 블록은 건너뛴다**. 후속 단계에서는 포털의 실제 `delete-after` 값을 사용한다.
- **CLI 신규 생성인 경우만:** 구독 예산·KC quota·provider·RBAC 확인 후 다음을 실행한다. 전용 repro RG가 이미 있으면 중지한다. `what-if`는 템플릿을 서비스 측에서 검증하지만 실제 성공을 보장하지 않는다.

```powershell
if ($exists.Trim() -ne 'false') { throw '새 RG가 아닙니다. 기반 재생성을 중지합니다.' }
$Owner = (Read-Host 'owner 태그(담당 별칭)').Trim()
if (-not $Owner) { throw 'owner 필요' }
$Expiry = [datetimeoffset]::UtcNow.AddHours(48).ToOffset([timespan]::FromHours(9)).ToString('yyyy-MM-ddTHH:mm:sszzz')
if ((Read-Host "새 구독 범위에 $Rg 생성을 승인하려면 정확한 RG 이름 입력") -cne $Rg) { throw '승인 없음' }
az group create --subscription $Sub -n $Rg -l koreacentral --tags "owner=$Owner" 'purpose=demo' "azd-env-name=$Prefix" "delete-after=$Expiry" --only-show-errors -o none; NativeOK
```

다음 함수는 **새 repro의 RG 범위** 외 변경, 삭제, 승인 목록 밖 수정을 차단한다. 생성/변경 직전 실제 차이를 확인한 사람이 승인을 입력한다. 민감 값을 로그로 복사하지 않는다.

```powershell
function Invoke-ReproTemplate([string]$Name,[string]$Template,[string[]]$Bindings,[string[]]$MayModify=@()) {
    $g = az group show --subscription $Sub -n $Rg --only-show-errors -o json | ConvertFrom-Json; NativeOK
    $rid = "/subscriptions/$Sub/resourceGroups/$Rg"
    if ($g.id -ne $rid -or $Rg -ne "rg-$Prefix-repro" -or $g.location -ne 'koreacentral' -or
        $g.tags.'azd-env-name' -ne $Prefix -or $g.tags.purpose -ne 'demo' -or
        [datetimeoffset]::Parse($g.tags.'delete-after') -le [datetimeoffset]::UtcNow) { throw '환경 경계/기한 불일치' }
    $opts = @('--subscription',$Sub,'-g',$Rg,'-n',$Name,'--template-file',$Template,'--parameters') + $Bindings
    $p = az deployment group what-if @opts --no-pretty-print --only-show-errors -o json | ConvertFrom-Json; NativeOK
    if ($p.status -ne 'Succeeded') { throw 'what-if 실패' }
    $changes = @($p.changes | Where-Object { $_.changeType -notin @('Ignore','NoChange') })
    foreach ($c in $changes) {
        if (-not $c.resourceId.StartsWith("$rid/",[StringComparison]::OrdinalIgnoreCase) -or
            ($c.changeType -ne 'Create' -and -not ($c.changeType -eq 'Modify' -and $MayModify -contains $c.resourceId))) {
            throw "허용되지 않은 변경: $($c.changeType) $($c.resourceId)"
        }
        Write-Host $c.changeType $c.resourceId
        if ($c.changeType -eq 'Modify') { $c.delta | Select-Object path,propertyChangeType | Format-Table }
    }
    if (-not $changes.Count) { Write-Host '변경 없음'; return }
    if ((Read-Host "검토 후 '$Name@$Rg' 입력") -cne "$Name@$Rg") { throw '승인 없음' }
    $st = az deployment group create @opts --only-show-errors --query properties.provisioningState -o tsv; NativeOK
    if ($st -ne 'Succeeded') { throw "배포 상태: $st" }
}
```

**CLI로 새 기반을 만드는 경우에만** 실행한다. 아래 서류는 [포털과 같은 JSON](./portal-assets/foundation.json)이며 Storage public network access를 **Disabled**로 시작한다. 로컬 적재도 승인된 네트워크 경로 없이는 되지 않는다.

```powershell
$OperatorId = az ad signed-in-user show --query id -o tsv --only-show-errors; NativeOK
$Mail = (Read-Host '예산 알림 수신자 이메일').Trim()
if (-not ($OperatorId -as [guid]) -or $Mail -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { throw '운영자/알림 주소 확인' }
$params = @{operatorId=@{value=$OperatorId}; notificationEmail=@{value=$Mail}; chatSku=@{value='GlobalStandard'};
    budgetAmount=@{value=46}; budgetStartUtc=@{value=[datetime]::UtcNow.ToString("yyyy-MM-01'T'00:00:00'Z'")}}
$pf = Join-Path $Root ('.azure\foundation-'+[guid]::NewGuid().ToString('N')+'.json')
try {
    $body=@{'$schema'='https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#';contentVersion='1.0.0.0';parameters=$params}
    [IO.File]::WriteAllText($pf,($body | ConvertTo-Json -Depth 8),$utf8)
    Invoke-ReproTemplate 'repro-foundation' '.\docs\portal-assets\foundation.json' @(("@"+$pf))
} finally { if (Test-Path -LiteralPath $pf) { Remove-Item -LiteralPath $pf } }
```

**두 경로 공통:** 관리 평면의 태그와 기한을 검증하고 새 azd 환경과 동기화한다. 원본 검증기는 USD 46 / GS 1 unit / KC 가정이다. 다른 승인 사양이면 그 기대값을 검토해 별도 환경으로 관리한다.

```powershell
$g=az group show --subscription $Sub -n $Rg --only-show-errors -o json | ConvertFrom-Json; NativeOK
if ($g.id -ne "/subscriptions/$Sub/resourceGroups/$Rg" -or $g.tags.'azd-env-name' -ne $Prefix -or
    [datetimeoffset]::Parse($g.tags.'delete-after') -le [datetimeoffset]::UtcNow) { throw '원본 또는 만료 환경' }
azd env set DEMO_DELETE_AFTER $g.tags.'delete-after' -e $Prefix --no-prompt; NativeOK
& .\infra\Test-StageA.ps1 -SyncAzd
$cfg=azd env get-values -e $Prefix -o json --no-prompt | ConvertFrom-Json; NativeOK
if ($cfg.AZURE_RESOURCE_GROUP -ne $Rg -or $cfg.AZURE_SUBSCRIPTION_ID -ne $Sub) { throw 'azd가 새 RG를 가리키지 않음' }
```

`Test-StageA` 실패 시 예: 최초 계정 동시 변경 `RequestConflict`, 권한 전파, 예산 통화 미확인. `az deployment operation group list -g $Rg -n <실제-배포명>`에서 실패 자원만 식별한다. 구독 수준 삭제/재배포는 하지 않는다. 원본에서 `azd provision`이 자격 오류일 때도 같은 CLI principal의 검토된 ARM 배포로 해결했다.

### 3. 문서·목업·APIM 및 이미지 준비

**문서:** 원본 9개와 인쇄본 4개는 이미 있다. 평소엔 `verify-local`이면 충분하다. **다시 생성할 때만** 복사본에서 다음을 실행한다(검수된 배포 중 코퍼스에 그대로 덮어쓰지 않음). `Work`는 해당 작업만의 임시 폴더다. LibreOffice 및 Windows `Malgun Gothic` 필요.

```powershell
& $Py -m pip install -r tools\corpus\requirements.txt; NativeOK
npm ci --prefix tools\corpus --ignore-scripts; NativeOK
$Work=Join-Path $env:TEMP ('cps-docs-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $Work
$Corpus=Join-Path $Root 'data\docs'
& $Py -X utf8 tools\corpus\assets.py $Corpus $Work; NativeOK
node tools\corpus\office.cjs $Corpus $Work; NativeOK
& .\tools\corpus\Convert-Office.ps1 -Corpus $Corpus -Work $Work -Soffice (Read-Host '검증된 soffice.com 절대 경로')
& $Py -X utf8 tools\corpus\check.py $Root $Work; NativeOK
```

**목업과 B 이미지:** ACR build는 과금·쓰기 작업이다. 승인된 새 ACR인지 다시 확인한다. `de3/de4`는 원본 run ID이며 **재현 run ID·digest를 새로 기록**한다. `requirements-operator.txt`로는 mock/MAF 패키지가 모두 설치되지 않으므로 아래처럼 구분한다.

```powershell
$Acr=$cfg.DEMO_REGISTRY_NAME
$Tag='repro-'+[datetime]::UtcNow.ToString('yyyyMMddHHmmss')
& $Py -m pip install -r mock-api\requirements.txt httpx; NativeOK
Push-Location 'mock-api'
try {
    & $Py -X utf8 -m unittest -v test_mock; NativeOK
    az acr build --subscription $Sub -g $Rg -r $Acr -t "cps-mock:$Tag" -f Dockerfile --platform linux/amd64 .; NativeOK
} finally { Pop-Location }
Push-Location 'agents'
try { az acr build --subscription $Sub -g $Rg -r $Acr -t "cps-agent-b:$Tag" -f 'hosted-b\Dockerfile' --platform linux/amd64 .; NativeOK }
finally { Pop-Location }
$MockDigest=az acr repository show --subscription $Sub -n $Acr --image "cps-mock:$Tag" --query digest -o tsv; NativeOK
$BDigest=az acr repository show --subscription $Sub -n $Acr --image "cps-agent-b:$Tag" --query digest -o tsv; NativeOK
if ($MockDigest -notmatch '^sha256:[a-f0-9]{64}$' -or $BDigest -notmatch '^sha256:[a-f0-9]{64}$'){throw '불완전한 이미지 참조'}
$BImage="${Acr}.azurecr.io/cps-agent-b@$BDigest"
azd env set DEMO_HOSTED_IMAGE $BImage -e $Prefix --no-prompt; NativeOK
```

[포털 가이드 §5](./portal-guide.md)에서 만든 **새** 단일 테넌트 API client ID를 입력한다. 새 앱/서비스 주체를 생성할 권한은 Entra 관리자가 승인해야 한다. 다음 블록은 **신규 전용 APIM**의 기본 전역 정책만 수정할 수 있게 허용한다. API가 이미 있으면 중복 import하지 않는다.

```powershell
$ApiId=(Read-Host "새 $Rg 전용 API Application (client) ID").Trim()
if (-not ($ApiId -as [guid])) {throw '유효한 API client ID 필요'}
azd env set DEMO_API_APP_ID $ApiId -e $Prefix --no-prompt; NativeOK
Invoke-ReproTemplate 'repro-mock' '.\docs\portal-assets\mock-app.json' @("apiClientId=$ApiId","imageDigest=$MockDigest")
$HostName=az containerapp show -g $Rg -n cps-mock --subscription $Sub --query properties.configuration.ingress.fqdn -o tsv; NativeOK
if ($HostName -notmatch '^cps-mock\.[a-z0-9-]+\.koreacentral\.azurecontainerapps\.io$'){throw '예상 밖 목업 호스트'}
$Mock="https://$HostName"
azd env set DEMO_MOCK_ENDPOINT $Mock -e $Prefix --no-prompt; NativeOK
curl.exe -fsS --max-time 90 "$Mock/health"; NativeOK
$http=curl.exe -s -o NUL -w '%{http_code}' "$Mock/erp/materials/MAT-110"; NativeOK
if ($http -ne '401'){throw '익명 업무 API가 차단되지 않았음'}
$apimId="$($g.id)/providers/Microsoft.ApiManagement/service/$($cfg.DEMO_APIM_NAME)"
$present=az apim api list -g $Rg --service-name $cfg.DEMO_APIM_NAME --subscription $Sub --only-show-errors -o json | ConvertFrom-Json; NativeOK
if (@($present | Where-Object {$_}).Count){throw '빈 전용 APIM에서만 최초 import'}
Invoke-ReproTemplate 'repro-gateway' '.\docs\portal-assets\gateway.json' @("apiClientId=$ApiId","apiEndpoint=$Mock") @("$apimId/policies/policy")
# 승인된 읽기 시험: 실제 Job 이름과 이번 실행 ID를 기록한다.
az containerapp job start -g $Rg -n cps-mcp-read-check --subscription $Sub --query name -o tsv; NativeOK
az containerapp job execution list -g $Rg -n cps-mcp-read-check --subscription $Sub -o table; NativeOK
```

Job의 `Succeeded`와 `MCP_LIST`, `MCP_OK … MAT-110,MAT-310`을 대조한다. `HTTP 503` 시 `mock-state` 영속 저장, MI·승인된 데이터 경로도 확인한다. 이미지를 잘 빌드해도 사람 승인/영속성을 입증한 것은 아니다. 템플릿을 다시 내보낼 필요가 있을 때만 `python gateway\prepare.py` 후 `.\docs\portal-assets\Export-PortalTemplates.ps1`을 사용한다. 내보내기는 **로컬**이고 Azure에 적용하지 않는다.

### 4. Document Layout·지식 원본·KB

먼저 네트워크 관리자가 **업로더/인덱서/ACA** 각각의 접근 방법을 승인해야 한다. 아래 첫 데이터 평면 조회가 403이면 **여기서 중지**한다. 다른 사용자 키나 임시 공용 계정으로 대체하지 않는다.

```powershell
& $Py -X utf8 ingestion\baseline.py verify-access; NativeOK
& $Py -X utf8 ingestion\baseline.py upload; NativeOK
& $Py -X utf8 ingestion\baseline.py verify-uploaded; NativeOK
# cps-simple을 포털에서 만들었을 때:
& $Py -X utf8 ingestion\search_pipeline.py configure; NativeOK
# 대안: 아직 포털 원본이 전혀 없고 코드 생성이 승인되었다면 위 한 줄 대신
# & $Py -X utf8 ingestion\search_pipeline.py configure --create-blob-source
& $Py -X utf8 ingestion\search_pipeline.py publish; NativeOK
& $Py -X utf8 ingestion\search_pipeline.py audit; NativeOK
```

`configure`는 `cps-layout-blob`, `cps-layout-v1`, `cps-layout-skill`, `cps-layout-indexer`를 create-only로 만든다. `file_data → text_sections[*].content/locationMetadata.pageNumber`를 자식 청크에 투영한다. `publish`는 두 실행 이력과 문서별 원본 해시·페이지를 대조하고 Excel 셀/조항을 merge → read-back → 인덱스 원본 `cps-layout` 및 KB `cps-design-kb`를 생성한다. 키 없는 청구는 `AIServicesByIdentity`+Foundry `subdomainUrl`; Search MI의 DI 과금 역할과 embedding 호출 역할은 별개다. **409/412/추출 불일치 때 기존 개체를 지우고 재시도하지 말고** 실패 자원·실행 ID·파일별 성공/실패/건너뜀·청크 수·이유를 기록한다.

### 5. Toolbox·A/B·승인 권한

```powershell
& $Py -X utf8 agents\gateway_connections.py apply; NativeOK
& $Py -X utf8 agents\gateway_connections.py verify; NativeOK
& $Py -X utf8 agents\configure.py connections; NativeOK
$Project=$cfg.DEMO_PROJECT_ENDPOINT
$KbUrl="https://$($cfg.DEMO_SEARCH_NAME).search.windows.net/knowledgebases/cps-design-kb/mcp?api-version=2026-10-01"
azd ai connection create cps-iq --kind remote-tool --target $KbUrl --auth-type agentic-identity --audience 'https://search.azure.com/' --project-endpoint $Project -e $Prefix --no-prompt; NativeOK
& $Py -X utf8 agents\configure.py toolbox; NativeOK
$ToolsUrl="$Project/toolboxes/cps-design-tools/mcp?api-version=v1"
azd ai connection create cps-agent-tools --kind remote-tool --target $ToolsUrl --auth-type agentic-identity --audience 'https://ai.azure.com' --project-endpoint $Project -e $Prefix --no-prompt; NativeOK
& $Py -X utf8 agents\configure.py candidate-a; NativeOK
& $Py -X utf8 agents\configure.py candidate-b --image $BImage; NativeOK
```

`configure.py connections`가 출력하는 연결 계획과 target을 먼저 검토한다. 위 예는 **새로운** `cps-iq`, `cps-agent-tools`에만 적용한다. 기존에는 `--force`를 쓰지 않는다. `draft` **(Preview)**가 지원되지 않으면 후보 생성이 release로 바뀔 수 있어 스크립트는 즉시 비활성화하고 중단한다. 포털에서 A를 이미 release했다면 후보 명령을 이어 붙이지 말고 버전/권한을 별도로 검토한다.

**후보 신원과 쓰기 분리:** 새 후보의 실제 agent OID를 가져와 [포털 §1, §7–9](./portal-guide.md)의 최소 역할을 할당한다. `gateway/main.bicep`의 `agentAObjectId`, `agentBObjectId`, `reviewerObjectId`, `infra/mock-app.bicep`의 `reviewerObjectIds`를 실제 값으로 매핑한다. 본문이 바뀐 **전용 mock 1개와 APIM 정책 등 대상별 what-if**를 새로 검토·승인한다. 임의 사용자 자동 등록 금지. `Ecr.Review`를 받은 전용 위임 클라이언트/검토자 신원은 노트북 측 `DEMO_REVIEW_CLIENT_ID`와 대응해야 한다. 준비 전은 읽기만 허용한다.

후보 컨텍스트에서 실제 Toolbox MCP `initialize → tools/list` 결과를 받아 `project`, `toolbox`, 테스트한 `version`, `agent`, `candidate`, 원본 `tools` 배열이 있는 영수증을 `.azure` 아래 저장한다. **영수증을 합성하는 스크립트는 없다.** 7개 정확·`plm_write.createEcr: always`·다른 6개 읽기·동일 default 버전을 입증할 수 없으면 이 두 명령을 실행하지 않는다.

```powershell
$ReceiptA=Read-Host 'A 후보의 검증된 tools/list 영수증 경로'
$ReceiptB=Read-Host 'B 후보의 검증된 tools/list 영수증 경로'
& $Py -X utf8 agents\configure.py agent-a --surface $ReceiptA; NativeOK
& $Py -X utf8 agents\configure.py agent-b --image $BImage --surface $ReceiptB; NativeOK
```

**B 계약:** [server.py](../agents/hosted-b/server.py)에서 요청별 MAF `Agent`, Foundry chat client, 공유 `FoundryToolbox`, `ResponsesHostServer`(8088)를 조합한다. 알려진 쓰기에 메타데이터가 `always`인 경우에만 `always_require`; 알 수 없는 도구·승인 정보는 거부. 모델에 승인 버튼을 대신 누르게 하지 않는다. `FOUNDRY_` 환경변수를 추가하지 않는다. `DEMO_PROJECT_ENDPOINT`, `TOOLBOX_ENDPOINT`만 명시 주입한다.

### 6. 가드레일·평가·Rev.D·레거시

```powershell
& $Py -X utf8 ops\shields.py inspect; NativeOK       # 현행 11개 보호와 실제 배포 사양 확인
& $Py -X utf8 ops\shields.py create; NativeOK        # 복제 + 문서 입력 차단 하나
& $Py -X utf8 ops\shields.py bind; NativeOK          # 정책 이름 외 변경이면 중지
& $Py -X utf8 ops\benign_controls.py inspect; NativeOK
# 승인된 경우에만: 모델 호출 2건, 도구 없음
& $Py -X utf8 ops\benign_controls.py run; NativeOK
```

노트북 [legacy_call.ipynb](../notebooks/legacy_call.ipynb)을 운영자 Python 커널에서 열고 기본 OFF부터 시작한다. 검토자를 **실제로 지정하고 위임 동의까지 마친 뒤에만** `azd env set DEMO_REVIEW_CLIENT_ID <새-대화형-검토-앱의-client-id> -e $Prefix`로 새 환경을 연결한다(키가 아님). 첫 조회는 슬롯별 새 대화, ECR은 직접 검토·별도 위임 로그인 후에만 승인한다. 승인 전/거절/만료에는 `createEcr` 실행 없음, 승인 후 `getEcr` 번호 일치. 노트북 출력·토큰을 저장하지 않는다.

```powershell
$Versions=@{A=(Read-Host 'A 단일 release 버전'); B=(Read-Host 'B 단일 release 버전')}
foreach ($Slot in 'A','B') {
    & $Py -X utf8 evals\batch.py capture --agent $Slot --phase C --version $Versions[$Slot]; NativeOK
}
# G20/G21: 노트북에서 사람이 수행한 거절/승인 trace와 실제 DB 전후 건수를 독립 검토한다.
# 아래 arrays에는 이 RUN의 파일만 선택한다(모든 과거 jsonl을 glob하지 않는다).
$CTraces=@((Read-Host 'A 검토된 C 읽기 trace 경로'),(Read-Host 'B 검토된 C 읽기 trace 경로'),
           (Read-Host 'A 실제 사람 trace 경로'),(Read-Host 'B 실제 사람 trace 경로'))
& $Py -X utf8 ingestion\revision.py inspect --to D; NativeOK
# 사용자 확인 → A와 B 모두 Disable → indexer가 idle인 것을 본 뒤에만:
& $Py -X utf8 ingestion\revision.py apply --to D --confirm replace-D01C-with-D01D --baseline-traces @CTraces; NativeOK
# 파일 해시·옛 청크 제거·새 페이지 재검증 → 사용자 확인 후 A/B Enable, 새 대화:
foreach ($Slot in 'A','B') {
    & $Py -X utf8 evals\batch.py capture --agent $Slot --phase D --version $Versions[$Slot]; NativeOK
}
$Traces=$CTraces+@((Read-Host 'A 검토된 D trace 경로'),(Read-Host 'B 검토된 D trace 경로'))
& $Py -X utf8 evals\batch.py score --traces @Traces; NativeOK
foreach ($Slot in 'A','B') {
    & $Py -X utf8 evals\batch.py submit-kc --agent $Slot --traces @Traces; NativeOK
}
```

등록 결과에 대한 G20/G21은 일반 질의 재생이 아니다. [records() 계약](../evals/batch.py)의 `phase=human-trace`, `origin=human-trace`, 실제 `response_id`, `version_checked`, `tool_events`, `elapsed_s`, `human_evidence.receipt_id/decision/row_delta`를 보존한다. 승인 시 `registered_id/readback_id/retry_id`가 같은지 본다. `ECR-DEMO-0002`는 **슬롯별 초기 seed 한 건**에서만의 기대값이다. 양쪽의 G01/05/08/19/20/21에 독립 검토 `review.correct=true`가 없으면 D 전환하지 않는다.

교체 실패 시 양쪽을 중지한 채 `revision.py inspect --to C`로 범위를 보고, 별도 복구 승인 후 `apply --to C --confirm replace-D01D-with-D01C`로 되돌린다. 최종 평가는 **각각 C 읽기 22 + 사람 기록 2 + D 읽기 1 = 25행**만 제출한다. `submit-kc`는 이미 기록된 답을 `jsonl/file_id`로 평가하며 agent를 target으로 재호출하지 않는다. `eval_id`, `run_id`, 종료 상태·인용·기권·승인 성공 여부를 [보고서](./eval-report.md)와 같은 형식에 적는다.

**근거와 다음 단계:** [Learn Layout](https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-document-intelligence-layout) · [MAF hosted](https://learn.microsoft.com/en-us/agent-framework/hosting/foundry-hosted-agent) · [Toolbox 승인](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/use-toolbox-hosted-agent#enforce-tool-approval) · [기수집 JSONL 배치](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/cloud-evaluation-datasets) · [체크리스트](./repro-checklist.md). 삭제는 [포털 가이드 §14](./portal-guide.md)의 새 RG·신규 Entra 객체별 승인으로만 시행한다.
