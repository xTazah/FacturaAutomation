import json

DEFAULTS = {
    "window_width": 1280,
    "window_height": 720,
    "camera_source": "0",
    "openai_model": "gpt-4.1-mini",
    "google_sheets_enabled": False,
}


class SettingsManager:
    def __init__(self, filepath="settings.json", overrides=None):
        self.filepath = filepath
        self.settings = {**DEFAULTS, **self.load_settings()}
        # overrides are used for one run only (e.g. the demo recorder) and never saved
        self.overrides = overrides or {}

    def load_settings(self):
        try:
            with open(self.filepath, "r") as file:
                return json.load(file)
        except FileNotFoundError:
            return {}

    def save_settings(self):
        with open(self.filepath, "w") as file:
            json.dump(self.settings, file, indent=4)

    def get(self, key, default=None):
        if key in self.overrides:
            return self.overrides[key]
        return self.settings.get(key, default)

    def set(self, key, value):
        self.settings[key] = value
        self.save_settings()
