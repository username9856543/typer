# Copy your text to the clipboard, run the script (python3 typer_1.2.py in terminal), click into the target window. 

import math
import re
import socket
import random
import re
import string
import sys
import threading
import time
from pathlib import Path

try:
  import pyautogui  # type: ignore[import-not-found]
except ModuleNotFoundError:
  print("Error: pyautogui is required to run this script.")
  sys.exit(1)

try:
  import pyperclip  # type: ignore[import-not-found]
except ModuleNotFoundError:
  print("Error: pyperclip is required to run this script.")
  sys.exit(1)

try:
  import keyboard  # type: ignore[import-not-found]
except ModuleNotFoundError:
  keyboard = None

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True  # slam the mouse into a screen corner to abort


# -------------------------------------------- config (the stuff u can change) ---
LANGUAGE = 'auto'  # 'auto' (detect from the text), 'en' or 'de'
KEYBOARD_LAYOUT = None  # None = follow language; or force 'qwerty' / 'qwertz'

BASE_MIN_WPM = 60  # each run picks one speed in this range 
BASE_MAX_WPM = 100 # make slow cuz u slow #notonthatgrindset 
WPM_FLOOR = 30  # hard limits after all modifiers
WPM_CEIL = 130

WARMUP_SECONDS = 40  # time constant for getting up to speed
WARMUP_PENALTY = 0.25  # start percentage slower 
FATIGUE_START = 600  # seconds before fatigue begins 
FATIGUE_RAMP = 900  # how slowly fatigue builds  
FATIGUE_MAX_DROP = 0.18  # percent slower when tired 

TYPO_BASE = 0.015  # baseline chance per letter, scaled by speed/length/fatigue
TYPO_MAX = 0.06 # again u slow make lots 
CASCADE_TYPO_CHANCE = 0.40  # typos not noticed immediately

# Per-language behaviour. To add a language: add a profile here and a
# common_words_<code>.txt file next to this script.
PROFILES = {
    'en': {
        'layout': 'qwerty',
        # Reference word length: longer than this = slower per character
        'len_ref': 4,
        # Pause before long/unfamiliar words (length, chance)
        'long_word': 7,
        'long_hesitate': 0.08,
        # Shift hesitation for capitals (chance, seconds). Rare in English,
        # so every capital gets a small hesitation.
        'shift_chance': 1.0,
        'shift_pause': (0.08, 0.22),
        'fast_bigrams': {
            'th', 'he', 'in', 'er', 'an', 're', 'on', 'at', 'en', 'nd', 'ti',
            'es', 'or', 'te', 'of', 'ed', 'is', 'it', 'al', 'ar', 'st', 'to',
            'nt', 'ng', 'ou', 'ha', 'se', 'le', 'me', 'de',
        },
        # Tokens ending in "." that do NOT end a sentence
        'abbrevs': {
            'e.g.', 'i.e.', 'etc.', 'mr.', 'mrs.', 'ms.', 'dr.', 'vs.',
            'prof.', 'approx.',
        },
    },
    'de': {
        'layout': 'qwertz',
        # longer average
        'len_ref': 6,
        'long_word': 10,
        'long_hesitate': 0.12,
        # more often capitalization therefore less hesitate
        'shift_chance': 0.35,
        'shift_pause': (0.05, 0.15),
        'fast_bigrams': {
            'en', 'er', 'ch', 'de', 'ei', 'ie', 'nd', 'te', 'in', 'ge', 'un',
            'es', 'ng', 'ic', 'he', 'be', 'st', 'sc', 'ne', 'ra', 're', 'ha',
        },
        'abbrevs': {
            'z.b.', 'd.h.', 'u.a.', 'o.ä.', 'usw.', 'bzw.', 'ca.', 'vgl.',
            'ggf.', 'evtl.', 'nr.', 'etc.', 'bspw.', 'dr.', 'prof.', 'hr.',
            'fr.', 'str.', 'inkl.', 'zzgl.', 'sog.', 'z.t.', 'u.v.m.',
        },
    },
}

PUNCT = string.punctuation + '„“”‚‘’«»—–…'

# in the clurb we all neighbors
LAYOUTS = {
    'qwerty': ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'],
    'qwertz': ['qwertzuiopü', 'asdfghjklöä', 'yxcvbnm'],
}
ROW_OFFSETS = (0.0, 0.25, 0.75)  # stagger


def build_neighbors(rows):
  pos = {}
  for r, row in enumerate(rows):
    for c, key in enumerate(row):
      pos[key] = (c + ROW_OFFSETS[r], r)
  out = {}
  for key, (x, y) in pos.items():
    out[key] = ''.join(
        other
        for other, (ox, oy) in pos.items()
        if other != key and math.hypot(x - ox, y - oy) <= 1.26
    )
  return out 


# ---------------------------------------------------------- common words ---
def load_words(path):
  with open(path, encoding='utf-8') as f:
    return {
        line.strip().lower()
        for line in f
        if line.strip() and not line.startswith('#')
    }


def load_word_lists():
  # Loads common_words_<lang>.txt 
  lists = {}
  for path in Path(__file__).resolve().parent.glob('common_words_*.txt'):
    lists[path.stem.split('_')[-1].lower()] = load_words(path)
  return lists


WORD_LISTS = load_word_lists()


def detect_language(text):
  words = [w.strip(PUNCT).lower() for w in text.split()[:400]]
  words = [w for w in words if w]
  langs = [lang for lang in PROFILES if lang in WORD_LISTS]
  if not words or not langs:
    return 'en'
  scores = {
      lang: sum(w in WORD_LISTS[lang] for w in words) / len(words)
      for lang in langs
  }
  if 'de' in scores and re.search('[äöüß]', text.lower()):
    scores['de'] += 0.05
  return max(scores, key=scores.get)


# Filled in by configure() once the language is known
ACTIVE = {}


def configure(lang):
  ACTIVE.update(PROFILES[lang])
  ACTIVE['lang'] = lang
  ACTIVE['layout'] = KEYBOARD_LAYOUT or PROFILES[lang]['layout']
  ACTIVE['common'] = WORD_LISTS.get(lang, set())
  ACTIVE['neighbors'] = build_neighbors(LAYOUTS[ACTIVE['layout']])


# ------------------------------------------------------------------ stop ---
stop_event = threading.Event()


class StopTyping(Exception):
  pass


def check_stop():
  if stop_event.is_set():
    raise StopTyping


def nap(seconds):
  # idek what to say im tired just i swear it makes sense probably
  end = time.monotonic() + seconds
  while True:
    check_stop()
    left = end - time.monotonic()
    if left <= 0:
      return
    time.sleep(min(left, 0.05))


# ---------------------------------------------------------------- rhythm ---
class Rhythm:
  # wpm track

  def __init__(self):
    self.t0 = time.monotonic()
    self.cruise = random.uniform(BASE_MIN_WPM, BASE_MAX_WPM)
    self.drift = 0.0
    self.burst_words = 0
    self.current_wpm = self.cruise
    self.chars_typed = 0

  def elapsed(self):
    return time.monotonic() - self.t0

  def fatigue(self):
    t = self.elapsed()
    if t <= FATIGUE_START:
      return 0.0
    return FATIGUE_MAX_DROP * (1 - math.exp(-(t - FATIGUE_START) / FATIGUE_RAMP))

  def wpm_for_word(self, word_len):
    t = self.elapsed()

    # Warm-up
    warm = 1 - WARMUP_PENALTY * math.exp(-t / WARMUP_SECONDS)

    # Mean-reverting random walk: speed wanders but doesn't jump around
    self.drift += -0.15 * self.drift + random.gauss(0, 2.5)
    self.drift = max(-15, min(15, self.drift))

    # generational lock in bursts lasting few words. 
    burst = 1.0
    if self.burst_words > 0:
      self.burst_words -= 1
      burst = 1.12
    elif random.random() < 0.02:
      self.burst_words = random.randint(8, 20)
      burst = 1.12

    # Shorter-than-typical words are fast, longer ones slower per character
    len_factor = max(0.75, min(1.1, 1.1 - 0.035 * (word_len - ACTIVE['len_ref'])))

    fatigue = self.fatigue()
    wpm = self.cruise * warm * (1 - fatigue) * burst * len_factor + self.drift
    self.current_wpm = max(WPM_FLOOR, min(WPM_CEIL, wpm))
    return self.current_wpm, fatigue


def char_delay(wpm, common, prev, ch):
  # 5 chars per "word" -> seconds per char = 60 / (wpm * 5) = 12 / wpm
  base = 12 / wpm
  # Lognormal: mostly near the average, occasional slow keystroke
  mult = min(3.0, random.lognormvariate(0, 0.28))
  if common:
    mult *= 0.5  # muscle memory
  if prev and (prev + ch).lower() in ACTIVE['fast_bigrams']:
    mult *= 0.8
  if prev and prev.lower() == ch.lower():
    mult *= 1.15  # same key twice is slightly awkward
  if not ch.isalpha():
    mult *= 1.3  # reaching for digits/symbols
  elif ord(ch) > 127:
    mult *= 1.15  # umlauts sit on the far right of the keyboard
  return max(0.02, base * mult)


def typo_chance(wpm, word_len, common, fatigue):
  speed = (wpm - WPM_FLOOR) / (WPM_CEIL - WPM_FLOOR)
  p = TYPO_BASE * (0.6 + 1.2 * speed)  # faster -> sloppier
  p *= max(0.7, min(1.6, 1 + 0.06 * (word_len - (ACTIVE['len_ref'] + 1))))
  p *= 1 + fatigue * 3  # tired -> sloppier
  if common:
    p *= 0.6
  return min(p, TYPO_MAX)


# ---------------------------------------------------------------- output ---
def paste_char(ch):
  pyperclip.copy(ch)
  pyautogui.hotkey('command' if sys.platform == 'darwin' else 'ctrl', 'v')
  time.sleep(0.04)


def emit(ch):
  # send one, paste non ascii
  if ch == '\n':
    pyautogui.press('enter')
  elif ch == '\t':
    pyautogui.press('tab')
  elif ord(ch) < 128:
    pyautogui.write(ch)
  else:
    paste_char(ch)


def type_with_delay(ch, rhythm, common, prev):
  check_stop()
  emit(ch)
  rhythm.chars_typed += 1
  nap(char_delay(rhythm.current_wpm, common, prev, ch))


def is_sentence_end(word):
 # true if token ends sentance 
  stripped = word.rstrip('“”"\'’‘»«)')
  if not stripped.endswith(('.', '!', '?')):
    return False
  if stripped.lower() in ACTIVE['abbrevs']:
    return False
  # ordinals german
  if ACTIVE['lang'] == 'de' and re.fullmatch(r'\d+\.', stripped):
    return False
  return True


def do_typo(word, i, rhythm, common):
 # mistake, fix. 
  ch = word[i]
  neighbors = ACTIVE['neighbors']
  if ch.lower() not in neighbors:
    return
  nxt = word[i + 1] if i + 1 < len(word) else ''

  kinds, weights = ['neighbor', 'double'], [6, 1]
  if nxt.isalpha() and nxt.lower() != ch.lower():
    # ie/ei 
    swap_w = 5 if (ch + nxt).lower() in ('ie', 'ei') else 2
    kinds += ['swap', 'omit']
    weights += [swap_w, 1.5]
  kind = random.choices(kinds, weights)[0]

  if kind == 'neighbor':
    junk, consumed = random.choice(neighbors[ch.lower()]), 1
    if ch.isupper():
      junk = junk.upper()
  elif kind == 'double':
    junk, consumed = ch + ch, 1
  elif kind == 'swap':
    junk, consumed = nxt + ch, 2
  else:  # omit: skipped a letter, only noticed a few letters later
    junk, consumed = '', 1

  k = random.choice([1, 1, 2, 3]) if random.random() < CASCADE_TYPO_CHANCE else 0
  if kind == 'omit':
    k = max(1, k)
  extras = word[i + consumed:i + consumed + k]

  typed = junk + extras
  prev = word[i - 1] if i > 0 else ''
  for c in typed:
    type_with_delay(c, rhythm, common, prev)
    prev = c

  # Realization lag grows with how long
  nap(random.uniform(0.1, 0.25) + 0.1 * len(extras))
  for _ in range(len(typed)):
    check_stop()
    pyautogui.press('backspace')
    nap(random.uniform(0.04, 0.09))
  nap(random.uniform(0.05, 0.12))


def type_word(word, rhythm):
  core = word.strip(PUNCT)
  common = core.lower() in ACTIVE['common']
  wpm, fatigue = rhythm.wpm_for_word(len(core))

  # Hesitation before long / unfamiliar 
  if (
      not common
      and len(core) >= ACTIVE['long_word']
      and random.random() < ACTIVE['long_hesitate']
  ):
    nap(random.uniform(0.3, 0.9))
  elif not common:
    nap(random.uniform(0.01, 0.05) * (1 + 0.1 * max(0, len(core) - 6)))

  p_typo = typo_chance(wpm, len(core), common, fatigue)
  prev = ''
  for i, ch in enumerate(word):
    if ch.isupper() and random.random() < ACTIVE['shift_chance']:
      nap(random.uniform(*ACTIVE['shift_pause']))  # shift key hesitation

    if ch.isalpha() and random.random() < p_typo:
      do_typo(word, i, rhythm, common)

    type_with_delay(ch, rhythm, common, prev)
    prev = ch

    # Punctuation pauses only at the end of the token
    at_tail = all(c in PUNCT for c in word[i + 1:])
    if ch in '.!?' and at_tail and is_sentence_end(word):
      nap(random.uniform(0.4, 0.95))
    elif ch in ',;:' and at_tail:
      nap(random.uniform(0.2, 0.45))


def type_gap(token, prev_word, rhythm):
  """Whitespace between words, plus the pause that follows."""
  newlines = token.count('\n')
  for ch in token:
    if ch == '\r':
      continue
    type_with_delay(ch, rhythm, False, '')

  fatigue = rhythm.fatigue()
  if newlines >= 2:
    nap(random.uniform(1.0, 3.0))  # new paragraph, gather thoughts
  elif newlines == 1:
    nap(random.uniform(0.5, 1.5))
  elif is_sentence_end(prev_word):
    nap(random.uniform(0.35, 0.75))
    if random.random() < 0.03:
      nap(random.uniform(2.0, 6.0))  # looked away after a sentence
  elif prev_word.endswith((',', ';', ':')):
    nap(random.uniform(0.15, 0.35))
  elif random.random() < 0.10:
    nap(random.uniform(0.25, 0.6))  # thinking mid-sentence #thinking #pondering #IQpill #philosophymaxxing
  else:
    nap(char_delay(rhythm.current_wpm, False, '', ' '))

  # Rare long distraction, a bit more likely when tired
  if random.random() < 0.004 * (1 + fatigue * 5):
    nap(random.uniform(2.0, 8.0))


def type_text(text):
  rhythm = Rhythm()
  tokens = re.findall(r'\S+|\s+', text)  # keeps newlines/tabs/multiple spaces
  prev_word = ''
  for tok in tokens:
    if tok.isspace():
      type_gap(tok, prev_word, rhythm)
    else:
      type_word(tok, rhythm)
      prev_word = tok
  return rhythm


# ------------------------------------------------------------------ main ---
_instance_lock = None  # kept referenced so the port stays bound

def ensure_single_instance(port=47653):
  # refuse second copy
  global _instance_lock
  _instance_lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
  try:
    _instance_lock.bind(('127.0.0.1', port))
  except OSError:
    print('Another typer instance is already running. Close it first')
    print('(Task Manager -> python.exe, or Ctrl+C in its terminal).')
    sys.exit(1)

def main():
  choice = (sys.argv[1] if len(sys.argv) > 1 else LANGUAGE).lower()
  if choice != 'auto' and choice not in PROFILES:
    print(f"Unknown language '{choice}'. Use one of: auto, {', '.join(PROFILES)}")
    sys.exit(1)

  print('Move your mouse into any screen corner to abort (PyAutoGUI Failsafe).')
  keyboard = None  # Bypasses the silent OS permission freeze

  text = pyperclip.paste()
  if not text:
    print('Error: Clipboard empty (T-T)')
    return

  lang = detect_language(text) if choice == 'auto' else choice
  configure(lang)
  print(f"Language: {lang} ({ACTIVE['layout'].upper()} typo model)")

  print('Switch to target window ₍^. .^₎⟆ Starting in 5 seconds...')
  for i in range(5, 0, -1):
    print(f'{i}...')
    time.sleep(1)

  start = time.monotonic()
  rhythm = None
  try:
    rhythm = type_text(text)
    print('\nFinished typing (^_^)')
  except (StopTyping, pyautogui.FailSafeException):
    print('\nEXECUTION HALTED ( ˶°ㅁ°) !!')
  except KeyboardInterrupt:
    print('\nInterrupted.')
  finally:
    pyperclip.copy(text)  # restore clipboard (non-ASCII chars use it)

  if rhythm is not None:
    minutes = (time.monotonic() - start) / 60
    if minutes > 0:
      print(f'Effective speed: {rhythm.chars_typed / 5 / minutes:.0f} WPM')


if __name__ == '__main__':
  main()

# ╔══════════════════════════════════╗
# ║ ada@file:$~                      ║
# ║ > wow what a cool program        ║
# ║ > i wonder who wrote this        ║
# ║ > |                              ║
# ╚══════════════════════════════════╝
