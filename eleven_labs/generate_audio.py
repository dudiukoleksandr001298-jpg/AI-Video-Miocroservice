from elevenlabs import ElevenLabs

from config import Config

client = ElevenLabs(
    api_key=Config.ELEVEN_LABS_API_KEY,
)


def generate_audio_from_text(text: str, model_id="eleven_multilingual_v2", output_format="mp3_44100_128",
                             language: str = None, gender: str = None, output_file="media/audio/output.mp3"):

    voice_id = "tmeLPQGqSqlJlpEJAnvM" if gender.lower() == 'female' else "Dkbbg7k9Ir9TNzn5GYLp"
    if language.lower() == "english":
        voice_id = "21m00Tcm4TlvDq8ikWAM" if gender.lower() == 'female' else "ErXwobaYiN019PkySvjV"

    audio = client.text_to_speech.convert_as_stream(
        voice_id=voice_id,
        output_format=output_format,
        text=text,
        model_id=model_id,
    )

    with open(output_file, "wb") as audio_file:
        for chunk in audio:
            audio_file.write(chunk)

    return audio
