from google.cloud import speech
from google.oauth2 import service_account


def transcribe_audio(audio_file_path):
    credentials = service_account.Credentials.from_service_account_file("gcp_key.json")
    client = speech.SpeechClient(credentials=credentials)

    with open(audio_file_path, "rb") as audio_file:
        content = audio_file.read()

    audio = speech.RecognitionAudio(content=content)
    config = speech.RecognitionConfig(
        encoding=speech.RecognitionConfig.AudioEncoding.MP3,
        sample_rate_hertz=20000,
        language_code="fi-FI",
        # language_code="en-US",
        # language_code="hi-IN",
        # alternative_language_codes=["hi-IN", "fi-FI", "en-US"],
        enable_automatic_punctuation=True,
        # model="phone_call",
    )

    response = client.recognize(config=config, audio=audio)
    for result in response.results:
        print("Transcript: {}".format(result.alternatives[0].transcript))
        print(f"result {result.language_code}")

        return result.alternatives[0].transcript, result.language_code


# transcribe_audio(audio_file_path="media/mp3-output-ttsfree(dot)com.mp3")
# transcribe_audio(audio_file_path="audio.mp3", language_code="fi-FI")
# transcribe_audio(audio_file_path="not_say_anything.mp3")
