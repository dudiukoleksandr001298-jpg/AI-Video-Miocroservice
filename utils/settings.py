import os

from dotenv import load_dotenv


def load_env_on_change():
    env_file = ".env"
    last_modified_time = os.path.getmtime(env_file)

    def check_env_changes():
        nonlocal last_modified_time
        current_modified_time = os.path.getmtime(env_file)
        if current_modified_time != last_modified_time:
            print("Reloading environment variables...")
            load_dotenv()
            last_modified_time = current_modified_time

    return check_env_changes
