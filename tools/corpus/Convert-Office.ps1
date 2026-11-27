[CmdletBinding()]
param([Parameter(Mandatory)][string]$Corpus, [Parameter(Mandatory)][string]$Work,
      [Parameter(Mandatory)][string]$Soffice)
$ErrorActionPreference = 'Stop'
$Corpus = (Resolve-Path -LiteralPath $Corpus).Path
$Work = (Resolve-Path -LiteralPath $Work).Path
$Soffice = (Resolve-Path -LiteralPath $Soffice).Path
$profile = ([uri](Join-Path $Work 'converter-profile')).AbsoluteUri
function Convert-Document([string]$format, [string]$out, [string[]]$inputs) {
    & $Soffice "-env:UserInstallation=$profile" --headless --nologo --nodefault --nofirststartwizard --convert-to $format --outdir $out @inputs
    if ($LASTEXITCODE -ne 0) { throw "LibreOffice exit $LASTEXITCODE on $format" }
    foreach ($file in $inputs) {
        $name = [IO.Path]::GetFileNameWithoutExtension($file) + '.' + $format.Split(':')[0]
        if (-not (Test-Path -LiteralPath (Join-Path $out $name))) { throw "Conversion did not produce $name" }
    }
}
$src=Join-Path $Corpus 'source'
$fixed=Join-Path $Corpus 'rendered'
$hold=Join-Path $Corpus 'holdout'
Convert-Document 'doc:MS Word 97' $src @((Join-Path $Work 'ARCHIVE_A.docx'))
Convert-Document 'xls:MS Excel 97' $src @((Join-Path $Work 'FORMMAP_A.xlsx'))
Convert-Document 'pdf' $fixed @((Join-Path $src 'DG-LBL-01_C.docx'),(Join-Path $src 'CHK-LBL_B.xlsx'),(Join-Path $src 'WI-READ_B_scan.docx'))
Convert-Document 'pdf' $hold @((Join-Path $hold 'DG-LBL-01_D.docx'))
Convert-Document 'pdf' $Work @((Join-Path $src 'PLM-GUIDE_A.pptx'),(Join-Path $src 'ARCHIVE_A.doc'),(Join-Path $src 'FORMMAP_A.xls'))
