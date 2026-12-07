# typer
## simple python script that simulates human typing from text copied to clipboard.
Very useful for anyone who needs some nice clean document history.

so basically i made this for me and my classmates, but i think this could be useful for a lot of people. 
im sure there are programs like this out there but i was too lazt to search for one plus i like to know how stuff works.
there are lots of comments so my tech illiterate friends (and self) can comprehend it, hopefully you can too (i talk to myself in the comments sometimes sorry) anyways, its very self explanetory and all the stuff u can customize is under a title like config i think.

so basically, it takes text from your clipboard and types it into the focused window.

## Features

- **Human-like typing speed** – Randomized typing speeds between configurable WPM min/max
- **Natural rhythm** – Variable delays between keystrokes, words, and sentences
- **Realistic typos** – Occasionally makes mistakes, then corrects them
- **Typing fatigue** – Gradually slows down during longer sessions
- **Warm-up period** – Starts slower and gradually reaches cruising speed
- **Language detection** – Automatically detects English or German text
- **Keyboard layouts** – Supports QWERTY and QWERTZ layouts
- **Language-specific behavior** – Different typing patterns, common words, and punctuation handling
- **Clipboard preservation** – Restores your original clipboard contents after execution
- **Emergency stop** – Move your mouse into any screen corner to immediately abort

## Supported Languages

English (`en` | QWERTY)
German (`de` | QWERTZ)

Automatic language detection is enabled by default.

## Installation

yall gotta have python first obvi

### 1. linux
   
🐧 

Install dependencies

sudo apt install python3 python3-pip python3-venv python3-tk python3-dev scrot **OR** sudo dnf install python3 python3-pip python3-tkinter scrot **OR** sudo pacman -S python python-pip tk scrot **OR** whatever other pretentious distros are being used these days surely you dont need me to type the whole cmd for you to copy paste if youre going that niche 

Clone the repository

git clone https://github.com/YOUR_USERNAME/typer.git
cd typer

Set up the environment

python3 -m venv .venv
source .venv/bin/activate
pip install pyautogui pyperclip

Note: X11 is recommended. Wayland may have limitations with simulated keyboard input. Additional system dependencies may be required depending on your distribution. Theres a price for being able to flex using some niche OS only 3 people know about. 

for new languages:
Place the language word-list files next to `typer_1.2.py`:

The word lists should contain one common word per line. Lines beginning with `#` are ignored

this is for language detection/behavior cuz yk words like i, a, an, etc. are obvi typed faster like muscle memory yk soooo ye if youre adding a lanuage or you wanna switch out the words in the en/de files do that 

### 2. windows

clone repository:
```bash
git clone https://github.com/YOUR_USERNAME/typer.git
cd typer
```

install dependencies:
```bash
pip install pyautogui pyperclip keyboard 
```
same as above for new languages duh 

### 3. macos

my mac broke so take my words with a grain of salt 

Clone the repository
git clone https://github.com/YOUR_USERNAME/typer.git
cd typer
Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate
Install dependencies
python -m pip install --upgrade pip
python -m pip install pyautogui pyperclip

based on research u gotta grant the required permissions:
Go to:
System Settings → Privacy & Security
Depending on your macOS version, enable the necessary permissions for your terminal application:
- Accessibility
- Input Monitoring, if requested

## Usage

### 1. Copy your text

Copy the text you want the program to type to your clipboard.

### 2. Run the script

```bash
python3 typer_1.2.py
```
 or put en/de or your own language after then its not auto detected 
 
### 3. Select the target window

You have 5 seconds to switch to the window where you want the text typed,

The program will then start typing automatically.


## Configuration

like i said b4 you can customize the typing behavior 

Example configuration:

```python
LANGUAGE = 'auto'
KEYBOARD_LAYOUT = None

BASE_MIN_WPM = 60
BASE_MAX_WPM = 100

WPM_FLOOR = 30
WPM_CEIL = 130

WARMUP_SECONDS = 40
FATIGUE_START = 600
```

## Safety

- **Emergency stop:** Move the mouse into any screen corner to trigger PyAutoGUI's failsafe.
- **Clipboard:** Your original clipboard contents are restored after execution.
- **Single instance:** The program uses a local socket lock to prevent multiple instances from running simultaneously.

Always test in a safe text field first. The program types into whichever window currently has focus, so make sure the correct application is selected. when making this i accidentally started running it so many times and i just had lorem ipsum everywhere ... dont be like me ToT

## Notes

- The script requires access to your desktop and keyboard input.
- macOS, Windows, and Linux may require different accessibility or input permissions, im not an expert on all OSs
- Language detection depends on the availability of the corresponding common-word files.
- QWERTY and QWERTZ are the currently supported keyboard layouts.
- Enjoy (not) typing !!!! ^3^
