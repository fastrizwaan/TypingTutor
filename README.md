<img src="data/icons/hicolor/scalable/apps/io.github.fastrizwaan.TypingTutor.svg" alt="" width="128" height="128">

# Typing Tutor

Learn to touch type with sentences nobody has ever written before:

> If some barnacle dismantles your violin, irritate it anonymously.

Typing Tutor is a GNOME app, made with GTK 4 and libadwaita. It starts with four keys, adds new ones when you are
ready, and makes up its sentences as it goes, using only the keys you know.

## Features

**Courses**
- Touch Typing, thirteen lessons from the home row to the apostrophe; Speed Building, six lessons on each pair of fingers and everyday words; and extra courses for numbers, special marks, the number pad and stories.
- Every lesson is a few short exercises: new keys, a key drill, words and a text. Ticks show what you have finished, and your course is remembered.
- Choose your name on starting, or add a new student. The Welcome page then shows your course and how it is going. To change to another student, press your picture at the top of the sidebar.

**Lessons at your own pace**
- One key at a time, from four keys to the whole keyboard. A new key arrives when the last one feels settled.
- Keys you find hard turn up more often, and you can practise any single key.
- A map of the keyboard shows which keys are settled, which need practice and which are still to come. Choose one to practise it.
- A fingering chart shows which finger to use for each new key: every finger has its own colour, and a dashed line leads from its home key.
- If you can already type, a short starting test finds your place.
- Lessons for the number pad.

**Tests and progress**
- Tests on the keys you know, five short stories, or any plain text file of your own.
- A report with your speed and accuracy, overall and for every key, and how your tests are getting faster.
- Separate progress for everyone who shares the computer.

**Letter Invasion**
- An arcade typing game where you type falling words before they hit the ground, dodging fast Firecrackers and catching Mail Coaches. You can start at any round from 1 to 9.
- Scoring builds with each letter (10, 20, 30, … points), Firecrackers earn 50 points, Mail Coaches count double, and every typo costs 10 points.

**Preferences**
- A choice of twelve themes, dark and light, including GNOME's own colours, or one that follows the system's light or dark style and accent colour, and of two layouts: a page set into the window, or one that reaches its edges. The sidebar can be on either side, and lessons can take its colour. The keys and the board of the lesson keyboard can swap colours, separately in light and dark themes, and hands lie on it to show how to reach each new key, or every key, or never.
- Your speed goal, and the number and length of drills.
- Harder keys, off until you want them: brackets, double quotes, money signs and programming symbols.
- Sound, two spaces after a sentence, and whether the keyboard is always shown.

The lessons are in English, and the fingering chart shows a US QWERTY keyboard.

## Installing

First get the source:

    git clone https://github.com/fastrizwaan/TypingTutor.git
    cd TypingTutor

Then choose **one** of these. Installing in more than one way can put the app in your menu twice.

| | Install | Remove |
|---|---|---|
| Flatpak, for you alone | `./install.sh` | `./install.sh --uninstall` |
| In `/usr/local`, for everyone | `sudo ./setup --install` | `sudo ./setup --uninstall` |
| With pip, for you alone | `pip install --user .` | `pip uninstall TypingTutor` |

Afterwards, open Typing Tutor from your applications. Removing the app keeps your progress.

### Flatpak

This needs `flatpak`. The GNOME runtime and the build tools are fetched from Flathub if you do not have them, which
can be a large download. Run `./install.sh` again to update after changing the source.

To make a `TypingTutor.flatpak` file to share, without installing it, run `./flatpak/build.sh`.

### /usr/local and pip

These use your system's own libraries: Python 3.10 or newer, PyGObject, GTK 4, libadwaita 1.6 or newer, and GStreamer
for sound.

    # Fedora
    sudo dnf install python3-gobject gtk4 libadwaita gstreamer1-plugins-base gstreamer1-plugins-good
    # Debian, Ubuntu
    sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good

`setup` checks for these first. To install somewhere else, such as your home folder, add a prefix,
and give the same one to uninstall:

    ./setup --install --prefix ~/.local

`./setup --help` lists every option.

pip copies the icon but cannot tell the desktop about it. If the menu shows the app without its icon, run:

    touch ~/.local/share/icons/hicolor

Some distributions do not let pip install outside a virtual environment; use one of the other ways there.

## Your progress

Each student is one small file in this folder, which is easy to back up or copy to another computer:

| Installed as | Folder |
|---|---|
| Flatpak | `~/.var/app/io.github.fastrizwaan.TypingTutor/data/TypingTutor/` |
| Anything else | `~/.local/share/TypingTutor/` |

The two are separate, so copy the files across if you change from one to the other.

## Adding your own words

Make a folder called `words` inside the progress folder above. Put a file in it with the same name as the
[list](src/typingtutor/words) you want to extend, such as `people.txt`:

    Aunt Bessie, bus conductor, goatherd

They will turn up in your lessons the next time you open the app.

## Working on it

    PYTHONPATH=src python3 -m typingtutor                   # run it without installing
    PYTHONPATH=src python3 -m typingtutor --sentences 30    # just read some sentences
    ./run-tests.sh                                          # run the tests

| What | Where |
|---|---|
| Words, one topic per file | `src/typingtutor/words/` |
| Sentence patterns, explained at the top of the file | `src/typingtutor/patterns.txt` |
| Stories | `src/typingtutor/stories/` |
| Courses and their lessons | `src/typingtutor/courses.py` |
| Order of the keys | `src/typingtutor/course.py` |
| Tunes, as notes | `src/typingtutor/sound.py` |
| Menu entry, icon and description | `data/` |
| Flatpak manifest | `flatpak/` |
| Name and app ID | `src/typingtutor/__init__.py`, `setup`, `install.sh`, `pyproject.toml`, and the files in `data/` and `flatpak/` |

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE).
