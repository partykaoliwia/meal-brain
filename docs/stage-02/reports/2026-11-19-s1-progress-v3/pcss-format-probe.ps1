param([string]$OutputPath = 'runs/pcss-format-probes.json')
$ErrorActionPreference = 'Stop'
$key = [Environment]::GetEnvironmentVariable('PCSS_API_KEY','User')
if ([string]::IsNullOrWhiteSpace($key)) { throw 'Brak klucza PCSS.' }
$handler = [System.Net.Http.HttpClientHandler]::new()
$handler.AllowAutoRedirect = $false
$http = [System.Net.Http.HttpClient]::new($handler)
$http.Timeout = [TimeSpan]::FromMinutes(3)
$http.DefaultRequestHeaders.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$key)
$records = @()
foreach ($model in @('Qwen3-VL-235B-A22B-Instruct-FP8','gemma-4-26B-A4B-it')) {
  foreach ($variant in @('schema_exclusive_minimum','schema_number','json_object')) {
    $number = @{type='number'}
    if ($variant -eq 'schema_exclusive_minimum') { $number.exclusiveMinimum = 0 }
    $schema = @{type='object';properties=@{value=$number};required=@('value');additionalProperties=$false}
    $format = if ($variant -eq 'json_object') { @{type='json_object'} } else { @{type='json_schema';json_schema=@{name='number_probe';strict=$true;schema=$schema}} }
    $body = @{model=$model;messages=@(@{role='system';content='Return only JSON. Copy the requested numeric value exactly.'},@{role='user';content='Return a JSON object with a single key value and numeric value 0.75. Expected answer: {"value":0.75}'});stream=$false;temperature=0;max_tokens=512;response_format=$format}
    $content = [System.Net.Http.StringContent]::new(($body | ConvertTo-Json -Depth 30),[Text.Encoding]::UTF8,'application/json')
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $response = $http.PostAsync('https://llm.hpc.psnc.pl/v1/chat/completions',$content).GetAwaiter().GetResult()
    $raw = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult().Replace($key,'[REDACTED]')
    $parsed = $raw | ConvertFrom-Json
    $record = [ordered]@{model=$model;variant=$variant;http=[int]$response.StatusCode;elapsedMs=$watch.ElapsedMilliseconds;prompt=$body.messages[1].content;response=$parsed}
    $records += $record
    $records | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath $OutputPath -Encoding utf8NoBOM
    $answer = if ($parsed.choices) { $parsed.choices[0].message.content } else { '[API error, see sanitized record]' }
    Write-Output ($model + ' / ' + $variant + ': HTTP ' + [int]$response.StatusCode + ', ' + $answer)
    $response.Dispose()
    $content.Dispose()
  }
}
$http.Dispose()
