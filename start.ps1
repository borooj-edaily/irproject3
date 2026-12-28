param([switch]$NoBrowser,[switch]$Test)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$py="$PSScriptRoot\runtime\python\python.exe"
$es="$PSScriptRoot\runtime\elasticsearch-8.15.0"
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONHOME=$null
$env:PYTHONPATH=$null
$env:ES_URL='http://127.0.0.1:9211'
$env:ES_INDEX='reuters_ir_1987'
$url='http://127.0.0.1:8011'
function Wait-ReutersService($uri){
 for($i=0;$i -lt 80;$i++){
  try{return Invoke-RestMethod $uri -TimeoutSec 4}catch{Start-Sleep 2}
 }
 throw "Service unavailable $uri - see data\es.err or data\api.err"
}
if(!(Get-NetTCPConnection -State Listen -LocalPort 9211 -ErrorAction SilentlyContinue)){
 Write-Host 'Starting the local search index...'
 $env:ES_JAVA_HOME="$es\jdk"
 $env:ES_JAVA_OPTS='-Xms1g -Xmx1g'
 $env:ES_PATH_CONF="$es\config"
 Start-Process -WindowStyle Hidden -FilePath "$es\bin\elasticsearch.bat" -WorkingDirectory $es -ArgumentList '-Ediscovery.type=single-node -Expack.security.enabled=false -Enetwork.host=127.0.0.1 -Ehttp.port=9211 -Etransport.port=9311 -Ecluster.name=reuters-desktop -Eingest.geoip.downloader.enabled=false' -RedirectStandardOutput "$PSScriptRoot\data\es.out" -RedirectStandardError "$PSScriptRoot\data\es.err"
}
$info=Wait-ReutersService $env:ES_URL
if($info.cluster_name -ne 'reuters-desktop'){throw 'Unexpected server on 9211'}
$health=Invoke-RestMethod "$env:ES_URL/_cluster/health?wait_for_status=yellow&timeout=90s" -TimeoutSec 100
if($health.timed_out){throw 'Index unavailable'}
$exists=Invoke-RestMethod "$env:ES_URL/_cat/indices?format=json&h=index"
if($exists.index -notcontains $env:ES_INDEX){
 Write-Host 'Building the index from local documents...'
 $env:REUTERS_STARTUP='1'
 & $py -u src/index_articles.py --es $env:ES_URL
 if($LASTEXITCODE){throw 'Indexing failed'}
}
if((Invoke-RestMethod "$env:ES_URL/reuters_ir_1987/_count").count -ne 21578){throw 'Unexpected document count'}
if(!(Get-NetTCPConnection -State Listen -LocalPort 8011 -ErrorAction SilentlyContinue)){
 Start-Process -WindowStyle Hidden -FilePath $py -WorkingDirectory $PSScriptRoot -ArgumentList '-m uvicorn src.api:app --host 127.0.0.1 --port 8011' -RedirectStandardOutput "$PSScriptRoot\data\api.out" -RedirectStandardError "$PSScriptRoot\data\api.err"
}
if((Wait-ReutersService "$url/autocomplete?q=coc").suggestions -notcontains 'BAHIA COCOA REVIEW'){throw 'Autocomplete failed'}
Write-Host "Reuters ready at $url"
if($Test){
 foreach($file in 'check_index','check_metrics','check_nlp','check_api'){
  & $py "src/$file.py"
  if($LASTEXITCODE){throw "Test failed: $file"}
 }
 Write-Host 'PASS all checks'
}
if(!$NoBrowser){Start-Process $url}

