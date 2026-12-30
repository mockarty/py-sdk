"""Print an Android recording. Replace the package with one on the device."""
from mockarty import UITest


if __name__ == "__main__":
    recording = (
        UITest("Read next article").platform("android").app_id("org.example.reader")
        .swipe(540, 1800, 540, 600, 350).scroll("down")
    )
    print(recording.to_json())
