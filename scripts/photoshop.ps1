[CmdletBinding(DefaultParameterSetName='Probe')]
param(
    [Parameter(Mandatory, ParameterSetName='Job')][int]$DocId,
    [Parameter(Mandatory, ParameterSetName='Job')][string]$Psd,
    [Parameter(Mandatory, ParameterSetName='Job')][string]$Job
)
$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -Encoding UTF8 -LiteralPath "$PSScriptRoot/photoshop.jsx"
if ($PSCmdlet.ParameterSetName -eq 'Job') {
    $path = (Get-Item -LiteralPath $Psd).FullName | ConvertTo-Json -Compress
    $call = "manga($DocId,$path,function(d,guard,layer,preview,place,save,layout){" + [Environment]::NewLine + $Job + [Environment]::NewLine + '})'
} else {
    $call = 'manga()'
}
$psApp = New-Object -ComObject Photoshop.Application
$psApp.DoJavaScript("(function(){" + $source + [Environment]::NewLine + "return $call;})()")
