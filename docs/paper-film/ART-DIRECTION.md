# Art direction: how a Paper Diorama film should look, move and sound

The reference is *The Shepherds of Bethlehem* (the complete shot list is
`tools/paper_film/examples/shepherds_of_bethlehem/film.py`; read it beside this page). Everything here is a rule
you can follow literally. When two rules pull against each other, the earlier one wins.

## 1. The look in one paragraph

A small theatre made of cut paper. Every thing is a flat shape of matte coloured paper with a soft edge and a
visible grain; shapes sit on separate sheets at different distances from the lens; real lamps light them, so
near sheets cast soft shadows on far ones and anything behind the focus goes slightly soft. People are robed
puppets with no faces. Light is the main actor: a fire, a lamp, a star, the glory of God. Nothing is drawn with
outlines, nothing is photographic, no text ever appears on screen, and there are no subtitles.

## 2. Rules that are never broken

1. No faces. No eyes, no mouths, on anyone, including Jesus, angels and animals beyond a simple head shape.
   Feeling is shown by the body (a pose from the catalog), by distance and by light.
2. God the Father is never drawn. His presence is light from above (`presence`, `glory`), a voice in the
   narration, and people's reaction.
3. Jesus is the `jesus` kind: white robe, red mantle. On the cross he is not shown: the crosses are far
   silhouettes on the hill (`golgotha`) and the story is told through the sky going dark and the people watching.
4. Nothing cruel is shown directly: no blood on people, no wounds, no bodies in pain. Violence happens between
   shots or as a consequence (the giant already fallen, the stones lying on the ground, the empty cross).
5. Colours come only from the palette in [CATALOG.md](CATALOG.md). One film uses one family of them (rule 4.1).
6. No words on screen, no captions, no logos, no borders.
7. The narration is never sped up, cut or re-pitched; pictures follow the voice, not the other way round.
8. Scripture decides what happens. Do not add miracles, sayings or symbols that the passage does not carry.

## 3. Staging: where things go

- The ground line sits in the lower third of a wide frame and the lower quarter to third of a tall frame. Sky is
  not empty space: it is where light comes from.
- Three depths in almost every shot: something near and dark that frames (grass, a rock, a wall), the subject in
  the middle, and far land or sky behind. A shot with only one depth looks like a flat drawing.
- One subject per shot. If the eye does not know where to go in half a second, the shot has too much in it:
  remove things, or move closer.
- People face what matters. Two people who speak face each other (`flip: -1` turns one to the left). A crowd
  faces the speaker. A person alone faces the light.
- Size tells importance and loneliness: a small figure under a huge sky is alone before God; a figure that fills
  the frame is a decision being made.
- Leave room in the direction of movement or gaze: someone walking right starts on the left side.
- Vertical Shorts: stack the picture. Light or sky at the top, the subject in the middle, a dark base at the
  bottom. Keep the subject within the middle half of the width (2.5 units either side of the camera's `x`), and
  never put anything important in the bottom sixth or top tenth, where the app's buttons and title sit.

## 4. Colour and light

1. **One palette per film**, chosen from the hour and the meaning, and announced by the first shot:

   | Time (`"time"`) | Feels like | Use for |
   |------|-----------|---------|
   | `night` (deep blues, one warm light) | watching, waiting, fear, wonder | the nativity, Gethsemane, Nicodemus, prison |
   | `dawn` (rose, peach, violet) | hope arriving, a new beginning | Easter morning, a call, an answer to prayer |
   | `day` (clear blue, sand, green) | teaching, work, plain truth | parables, healings, the sermon on the mount |
   | `dusk` (orange to purple) | an ending, a decision, mercy late in the day | the prodigal's return, Emmaus, Ruth |
   | `storm` (slate and black) | danger, judgment, the sea | the flood, Jonah, Sinai, the storm on the lake |
   | interiors (lamp gold and brown) | intimacy, family, prayer | the last supper, the upper room, a house |

   A film may travel from one palette to another once, when the story itself turns (the Shepherds film is night
   until the last minute, then dawn). It does not jump back and forth.
2. **One warm light against a cool world** (or one bright light in a dark room). The warm light is where the
   meaning is: the fire, the manger, the lamp, the open tomb. Do not light everything evenly.
3. **Glory is light, not an object.** Heaven opening is the sky itself brightening and every shadow swinging
   (`glory`), then, if the passage has one, an angel unfolding out of that light. Use it once per film at full
   strength; before and after, keep it small.
4. **Darkness is allowed.** A dark frame with one readable shape is better than a grey frame with ten. But the
   subject must still read on a phone at arm's length: if you squint at the preview and cannot tell what the
   shot shows, bring the camera closer or raise the light, do not add props.

## 5. The camera

- It always moves, slowly. Typical move: the distance shrinks by 8 to 15 percent over the shot (a slow
  push-in), or `x` drifts by 0.3 to 1.0. Fast moves are for one or two shots of a whole film.
- Never two neighbouring shots from the same distance. Alternate: wide (place) / middle (people) / close
  (detail) / wide again. After a very wide shot the next should be close, and the reverse.
- A push-in says "this matters"; a pull-back says "see how small / how large this is" and ends a chapter; a
  sideways drift follows people or time; a rise from the ground to the sky says "heaven is involved".
- Depth of field (`dof`) on every close and middle shot: the subject sharp, the far land soft. On very wide
  shots leave everything sharp.
- Cut on a word. A new shot starts on the word that names the new thing (`A(paragraph, "phrase")`), about a
  quarter of a second early (that lead is the default).
- Shot length: a Short changes picture every 4 to 12 seconds; a long film every 5 to 12 seconds in narration and
  holds up to 20 seconds on the two or three great moments. Under 2 seconds only for a deliberate jolt.
- Transitions: a plain cut inside a scene; a dissolve of about one second when place or time changes; a dip to
  black of 1.5 to 2.5 seconds between chapters. No other effects.

## 6. Movement inside the frame

- Small life everywhere, always on: stars twinkle, fire and lamps flicker, water laps, people breathe. The tool
  does this by itself.
- Big movement is rare and means something: the light arrives, the stone rolls, the sea opens, someone kneels.
  One big movement per shot, and at most one shot in four or five has one.
- Puppets move like paper puppets: they slide, bob, tip and unfold. They do not bend like real bodies. A change
  of pose is a `swap`, which looks like one cut-out being replaced by another: that is the style, use it.
- Miracles are quiet. Bread simply appears, one loaf after another; water darkens into wine; a man who was lying
  is now standing. Add a soft `shimmer`, not a flash. Reserve thunder and earthquake for the passages that have
  them (Sinai, the cross, the tomb, Philippi).

## 7. Rhythm and structure

A Short (35 to 60 seconds, 6 to 10 shots):

1. **0 to 3 s, the hook:** the strongest picture or the plainest question, already moving. Not a title, not a
   landscape with nothing in it.
2. **The place and the person** (one or two shots).
3. **The turn** (the miracle, the word, the choice): the best moment, given the most time.
4. **The reaction:** go close to the people it happened to.
5. **The meaning for the viewer:** one calm closing picture (the light that remains, an open door, dawn), held
   two seconds after the last word.

A long film (15 to 17 minutes, 120 to 160 shots), as in the Shepherds film:

| Act | In the example | What the pictures do |
|-----|----------------|----------------------|
| Cold open (first 45 s) | `o01` to `o08` | a flash of what is coming (the glory), then "but not yet": the plain night. A promise to the viewer |
| The ordinary world | `a..` | who these people are, wide and unhurried, the palette established |
| The news nobody has heard | `b..` | leave the main set: the town, the road, the decree. Variety of place before the event |
| The event | `c..`, `d..`, `e..` | the film's native shots: light arrives, the angel, the host. Longest holds, fullest music |
| The silence after | | the same field, dark again, almost no music: let the viewer breathe |
| The response | `f..` | movement: walking shots, a traveling camera, a walking figure in the score |
| The meeting | `g..` | interiors, warm light, the closest shots of the film, the slowest camera |
| The return | `h..` | the first set again, changed: dawn palette, people in new poses |
| To the viewer, and prayer | `i..`, `j..`, `k..` | earlier pictures come back (reused layers with new cameras), ending wide and still |

Bring pictures back. The last minutes of the Shepherds film reuse the layers of earlier shots with new framings
(`plates="..."`): the viewer recognises the fire, the field and the manger, and that recognition is the feeling
of an ending.

## 8. Sound

- The voice leads; music is felt more than heard. If you notice the music while the narrator speaks, it is too
  loud. Let it rise only in the pauses.
- Music marks chapters, not sentences: 6 to 12 cues in a long film, 1 to 3 in a Short, with silence between.
- Leave true silence (ambience only) before the turn of the story and for the words that matter most.
- Ambience (`bed`) is always present and always belongs to the place: night air on a hill, a quiet room, the sea.
- Effects only for things the viewer sees happen (thunder with lightning, a stone, a bell). Never use an effect
  to make a moment "exciting".

## 9. Before you call it finished

- [ ] The first second is a strong picture.
- [ ] No two neighbouring shots have the same distance.
- [ ] Every shot has one subject, and it reads at phone size.
- [ ] The palette is one family; the warm light is where the meaning is.
- [ ] Each big movement happens once and is given time before and after.
- [ ] Shots start on the words that name them.
- [ ] No faces, no text, no captions, nothing cruel shown.
- [ ] The last picture holds, then fades with the music.
- [ ] `check` is clean, the contact sheet was looked at shot by shot, `verify` is clean.
