[CmdletBinding(DefaultParameterSetName='Probe')]
param(
    [Parameter(Mandatory, ParameterSetName='Resources')][switch]$ResolveLabelPlus,
    [Parameter(ParameterSetName='Resources')][string]$LabelPlusScript,
    [Parameter(Mandatory, ParameterSetName='Job')][int]$DocId,
    [Parameter(Mandatory, ParameterSetName='Work')][switch]$PrepareWork,
    [Parameter(Mandatory, ParameterSetName='Work')]
    [Parameter(Mandatory, ParameterSetName='Job')][string]$Psd,
    [Parameter(Mandatory, ParameterSetName='Job')][string]$Job
)
$ErrorActionPreference = 'Stop'
if ($PrepareWork) {
    $page = Get-Item -LiteralPath $Psd
    if ($page.PSIsContainer -or $page.Extension -ne '.psd') { throw 'Expected a PSD file' }
    $chapter = $page.Directory
    if ($chapter.Name -in 'output','psd' -and $chapter.Parent) { $chapter = $chapter.Parent }
    $folder = Join-Path (Get-Location).Path 'tmp'
    foreach ($part in @($chapter.Parent, $chapter)) {
        if ($part -and $part.Parent) { $folder = Join-Path $folder $part.Name }
    }
    $run = Join-Path $folder ($page.BaseName + '-' + [guid]::NewGuid().ToString('N'))
    return [IO.Directory]::CreateDirectory($run).FullName
}

if ($ResolveLabelPlus) {
    if (!$LabelPlusScript) {
        $app = New-Object -ComObject Photoshop.Application
        $root = $app.DoJavaScript('Folder(app.path).fsName')
        if (!$root) { throw 'Photoshop installation directory unavailable' }
        $LabelPlusScript = Join-Path $root 'Presets/Scripts/LabelPlus_Ps_Script.jsx'
    }
    $entry = Get-Item -LiteralPath $LabelPlusScript
    if ($entry.PSIsContainer -or $entry.Extension -ne '.jsx') { throw 'Expected a LabelPlus JSX file' }
    $template = Join-Path $entry.DirectoryName 'ps_script_res/zh.psd'
    if (!(Test-Path -LiteralPath $template -PathType Leaf)) { throw "Missing Chinese template: $template" }
    return [pscustomobject]@{ Script = $entry.FullName; Template = $template }
}

$source = Get-Content -Raw -Encoding UTF8 -LiteralPath "$PSScriptRoot/photoshop.jsx"
if ($PSCmdlet.ParameterSetName -eq 'Job') {
    $path = (Get-Item -LiteralPath $Psd).FullName | ConvertTo-Json -Compress
    $call = "manga($DocId,$path,function(d,guard,layer,preview,place,save,layout){" + [Environment]::NewLine + $Job + [Environment]::NewLine + '})'
} else {
    $call = 'manga()'
}
$psApp = New-Object -ComObject Photoshop.Application
$psApp.DoJavaScript("(function(){" + $source + [Environment]::NewLine + "return $call;})()")
