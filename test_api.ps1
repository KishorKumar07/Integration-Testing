$collection = Get-Content 'test_collection_simple.json' -Raw
$frd = Get-Content 'test_frd_simple.txt' -Raw

$boundary = [System.Guid]::NewGuid().ToString()
$bodyLines = @()
$bodyLines += '--' + $boundary
$bodyLines += 'Content-Disposition: form-data; name="collection_file"; filename="test_collection_simple.json"'
$bodyLines += 'Content-Type: application/json'
$bodyLines += ''
$bodyLines += $collection
$bodyLines += '--' + $boundary  
$bodyLines += 'Content-Disposition: form-data; name="frd_file"; filename="test_frd_simple.txt"'
$bodyLines += 'Content-Type: text/plain'
$bodyLines += ''
$bodyLines += $frd
$bodyLines += '--' + $boundary + '--'

$body = $bodyLines -join "`r`n"

try {
    $response = Invoke-WebRequest -Uri 'http://localhost:8000/upload-and-test' -Method POST -ContentType "multipart/form-data; boundary=$boundary" -Body $body
    Write-Output $response.Content
} catch {
    Write-Output "Error: $($_.Exception.Message)"
    Write-Output "Response: $($_.Exception.Response.StatusCode)"
    if ($_.Exception.Response) {
        $stream = $_.Exception.Response.GetResponseStream()
        $reader = New-Object System.IO.StreamReader($stream)
        $responseBody = $reader.ReadToEnd()
        Write-Output "Response Body: $responseBody"
        $reader.Close()
        $stream.Close()
    }
}
