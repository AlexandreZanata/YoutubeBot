"""Do Not Be Afraid: a 60-second vertical Short cut from the Shepherds film (Luke 2:9-11).

The worked example for Shorts: nine shots, two of them ready-made moments, on a narration of seven short
paragraphs (`script.txt`, one paragraph per line). Build it with:

    python3 -m tools.paper_film voice  tools/paper_film/examples/do_not_be_afraid_short/film.py --script .../script.txt --audio NARRATION
    python3 -m tools.paper_film build  tools/paper_film/examples/do_not_be_afraid_short/film.py --out OUT.mp4

What to copy from it:
- A Short opens on its strongest picture within the first second and changes shot every 5 to 12 seconds.
- Wide view, then the event, then faces, then the meaning: never two shots in a row from the same distance.
- Layered shots (state=...) are cheap and carry most of the film; the three native shots carry the moving light.
- One palette for the whole Short: night blue with one warm light.
"""

from tools.paper_film.direction import A, FIRE, P, shot
from tools.paper_film.moments import moment

AFRAID = {"elder": ["cower", -1.5, 1], "middle": ["cower", 1.5, -1], "youth": ["cower", 2.7, -1]}
LISTEN = {"elder": ["kneel", -1.5, 1], "middle": ["kneel", 1.5, -1], "youth": ["kneel", 2.7, -1]}
SKY = {"glory_at": [0.5, 8.2], "angel_at": [0.6, 5.0, 1.0]}

FILM = {
    "slug": "do-not-be-afraid-short",
    "title": "Do Not Be Afraid",
    "channel": "whispers-from-heaven",
    "format": "tall",
    "language": "en",
    "pauses": {"default": 0.3, "pre_roll": 0.6, "tail": 2.2, "after": {2: 0.9, 5: 0.6}},
    "voice_gain_db": 0.8,      # Whispers From Heaven Shorts: ten percent more narration
    "shots": [
        # "It happened without warning." -- the plain night, one beat before everything changes
        shot("s01_night", 0.0, ["hill", {"shepherds": {"elder": ["sit", -1.5, 1], "middle": ["stand", 1.5, -1], "youth": ["lie", 2.9, -1]}}],
             [[0.4, 4.6, 16.0], [0.4, 4.4, 14.5]], dof=[1.5, 0.2], sound={"bed": "night"}, **FIRE),
        # "...an angel of the Lord stood before them, and the glory of the Lord shone around them."
        # the event itself: a ready-made moment (native: the light really arrives and swings every shadow)
        moment("shepherds_glory", "s02_glory", P(1, 0.2)),
        # "Not in the distance. Not across the valley. Around them." -- come down to the men: closer than the shot before
        shot("s03_around_them", A(1, "Not in the distance"), ["hill", dict(SKY, shepherds=AFRAID)], [[0.5, 3.3, 8.6], [0.3, 3.4, 7.6]],
             state={"glory": 1.0, "angel": 1.0, "stars": 0.5}, dof=[1.0, 0.25], sound={"bed": "night", "mood": "glory"}),
        # "And they were terrified. Of course they were." -- one man fills the frame
        shot("s04_terrified", P(2, 0.15), ["hill", dict(SKY, shepherds=AFRAID)], [[-1.5, 2.9, 4.6], [-1.4, 2.95, 4.1]],
             state={"glory": 1.0, "angel": 1.0, "stars": 0.5}, dof=[1.0, 0.4], sound={"bed": "night", "mood": "glory"}),
        # "Every shadow they knew was gone." -- pull far back: the whole field in the light
        shot("s05_no_shadow", A(3, "Every shadow they knew"), ["hill", dict(SKY, shepherds=AFRAID)], [[0.4, 4.8, 17.5], [0.4, 5.2, 19.5]],
             state={"glory": 1.0, "angel": 1.0, "stars": 0.5}, ease="smooth", sound={"bed": "night", "mood": "glory"}),
        # "And into that fear, the angel spoke." -- look up at the speaker (native: the angel breathes, real depth of field)
        shot("s06_angel", P(4, 0.2), ["hill", dict(SKY, shepherds=LISTEN)], [[0.6, 5.6, 10.5], [0.6, 5.3, 9.2]],
             native={"name": "hold", "state": {"glory": 0.9, "angel": 1.0, "stars": 0.5}}, sound={"bed": "night", "mood": "wonder"},
             trans=["dissolve", 0.8]),
        # "Do not be afraid. I bring you good news" -- the men have lifted their heads: they are listening now
        shot("s07_listening", P(5, 0.2), ["hill", dict(SKY, shepherds=LISTEN)], [[0.9, 3.2, 7.4], [0.5, 3.3, 6.6]],
             state={"glory": 0.9, "angel": 1.0, "stars": 0.5}, dof=[1.0, 0.3], sound={"bed": "night", "mood": "wonder"}),
        # "Then came the news itself. Today, in the town of David" -- where the news points
        shot("s08_town", P(6, 0.2), ["bethlehem", {"travellers": False}], [[0.2, 4.6, 15.0], [0.2, 4.3, 12.5]],
             sound={"bed": "night", "mood": "peace"}, trans=["dissolve", 1.0]),
        # "a Savior has been born to you." -- the last picture is the reason for all the others
        moment("manger_birth", "s09_manger", A(6, "a Savior has been born", 0.3), trans=["dissolve", 1.0]),
    ],
}
