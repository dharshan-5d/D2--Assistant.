"""Temporary probe: SAPI XML speech and a short recognition listen."""
import time

import comtypes.client
from comtypes.client import GetEvents, PumpEvents
from comtypes.gen import SpeechLib

voice = comtypes.client.CreateObject("SAPI.SpVoice")
voice.Volume = 0
# SVSFIsXML = 8
voice.Speak('<pitch absmiddle="4"><rate speed="2">probe</rate></pitch>', 8)
print("speak_ok")

reco = comtypes.client.CreateObject("SAPI.SpInprocRecognizer")
audio = comtypes.client.CreateObject("SAPI.SpMMAudioIn")
reco.AudioInputStream = audio
context = reco.CreateRecoContext()
context.EventInterests = int(SpeechLib.SREAudioLevel) | int(SpeechLib.SRERecognition)

seen = {"level": None, "text": None, "calls": []}

class Handler:
    def AudioLevel(self, StreamNumber, StreamPosition, AudioLevel):
        seen["level"] = int(AudioLevel)
        seen["calls"].append("level")

    def Recognition(self, StreamNumber, StreamPosition, RecognitionType, Result):
        try:
            seen["text"] = str(Result.PhraseInfo.GetText())
        except Exception as exc:
            seen["text"] = f"err {exc}"
        seen["calls"].append("rec")

conn = GetEvents(context, Handler(), SpeechLib._ISpeechRecoContextEvents)
grammar = context.CreateGrammar(1)
grammar.DictationLoad()
grammar.DictationSetState(1)

end = time.time() + 1.2
while time.time() < end:
    PumpEvents(0.05)

print("level", seen["level"])
print("text", seen["text"])
grammar.DictationSetState(0)
print("done")
