# Not-So-Secret Santa

This program draws names for a family gift exchange. It makes one gift-tag picture for each person. It also writes a script that texts each person their picture from Messages on a Mac.

![Sample gift tag](sample.png)

## The draw

- The random source is `secrets.SystemRandom`, the cryptographic random generator of the operating system.
- The program uses rejection sampling. It shuffles all names with a Fisher-Yates shuffle and keeps the result only if the result obeys every rule. Thus every valid draw has the same chance.
- The rules: nobody draws themselves, nobody draws a person in their own household, and (when `no_swaps` is true) no two people draw each other.
- The program saves the draw in `draw.dat`. A rebuild uses the same draw. The program never prints who drew whom.

## How to use it

Requirements: macOS, Python 3, and Pillow (`pip install pillow`).

1. Copy `people.example.json` to `people.json`.
2. Put each household in its own list. Give each person a name, a phone number in `+1XXXXXXXXXX` form, and `"text": true` or `false`.
3. Make a sample picture: `python3 make_kit.py sample`
4. Make the draw and the kit: `python3 make_kit.py build`
   The kit goes to `~/Downloads/secret-santa-texts/`.
5. Read `send-texts.sh` before you run it. The message text does not show the pairs. The pictures do.
6. Send: `bash ~/Downloads/secret-santa-texts/send-texts.sh`
   The script lists every name and number. It sends nothing until you type `yes`.

To draw again, run `python3 make_kit.py build --redraw`.

## What each person gets

1. Their gift-tag picture.
2. Two seconds later, a text with the gift limit and the name and number of their match's spouse or partner, for gift ideas.

## Privacy

`people.json` holds real phone numbers, and `draw.dat` holds the draw. The `.gitignore` file keeps both out of git. Do not commit them.

## Notes

- The first run asks you to let Terminal control Messages.
- For people without an iPhone, run `SERVICE=SMS bash send-texts.sh`. This needs Text Message Forwarding on your iPhone.
- The script copies the pictures to `~/Pictures/secret-santa-send` before it sends them.
