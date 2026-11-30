Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
try {
    $e = New-Object System.Speech.Recognition.SpeechRecognitionEngine
    Write-Output ("RECO " + $e.RecognizerInfo.Name + " " + $e.RecognizerInfo.Culture.Name)
    $e.Dispose()
} catch {
    Write-Output ("RECO_ERR " + $_.Exception.Message)
}
$s.Dispose()
