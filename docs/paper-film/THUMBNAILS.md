# Cover and thumbnail of a Paper Diorama film

Make these only after the whole film is exported and verified, because both are cut from the finished file.
Shorts do not get a custom thumbnail; this page is for long videos.

Two different images:

- The **cover** is one exact frame of the film, untouched, saved as PNG for the owner's review. The delivery
  note states its minute and second.
- The **thumbnail** is the picture YouTube shows in the feed: one real frame of the film, reframed to 1280x720
  and graded so it still reads when it is the size of a postage stamp. Nothing is painted in and no text is
  added.

## Rules for choosing the frame

1. **Show the heart of the story, not its loudest effect.** Ask "what is this film about, in one picture?" For
   *The Shepherds of Bethlehem* the first thumbnail was the angel in the opened sky. The owner rejected it and
   chose the nativity: the child in the manger, Mary beside him, the lamp above (frame 19300, 10:43.33). The
   spectacular frame showed an event; the chosen frame shows who the story is about. When in doubt, choose the
   person over the effect, the meeting over the miracle.
2. **One subject, large.** After cropping, the subject fills at least a third of the picture's height. A wide
   landscape with small figures is a good film frame and a bad thumbnail.
3. **One light.** A single warm light against dark surroundings (a lamp, a fire, an open door, dawn) pulls the
   eye in the feed. Evenly lit frames look flat when small.
4. **A person or a living thing is in it** (a figure, a child, a lamb), close to the light.
5. **Readable at 168 x 94 pixels.** That is the sidebar size. If the subject cannot be named at that size,
   choose another frame or crop tighter.
6. **True to the film.** It must be a frame that is really in the film, from a calm part of a shot (not in the
   middle of a dissolve, not during a camera shake).
7. **Different from the channel's recent thumbnails**: another subject, another dominant colour. Check the last
   uploads of the channel before deciding ([unique thumbnails](../../tools/ytbot/THUMBNAIL-RECOVERY.md)).
8. Nothing sacred is used as bait: no shock, no invented scene, no promise the film does not keep.

## Steps

1. List candidates. Read the shot list and note three to five shots that are the turn or the heart of the story.
   Pull one frame of each (`--at` is the position inside the shot, 0 to 1):

   ```bash
   python3 -m tools.paper_film still FILM.py g05_child candidate-1.png --at 0.7
   ```

   The command prints the film frame number; seconds = frame / 30.
2. Look at the candidates side by side and apply the rules above. Pick one. Keep a second choice.
3. Cut the thumbnail. `--crop` is `x0,y0,x1,y1` in fractions of the frame (0,0 is the top left); it is trimmed
   to 16:9 for you. Crop so the subject is large and slightly off centre, with the light inside the picture.

   ```bash
   python3 -m tools.paper_film thumbnail FILE.mp4 thumbnail.png --at 643.33 --crop 0.18,0.16,0.86,0.92 --look interior
   ```

   | `--look` | For frames that are |
   |----------|---------------------|
   | `night` | dark blue with one light (most outdoor night scenes) |
   | `interior` | lamp-lit rooms: lifts the middle tones so the room reads on a phone |
   | `warm` | firelight and sunsets |
   | `dawn` | rose and violet mornings |
   | `day` | bright daylight scenes |

4. Open `thumbnail.preview.jpg` (the same picture at 320x180 and 168x94). If the subject is not obvious in the
   small one: crop tighter, or go back to step 2.
5. Save the cover from the frame you want the owner to see first (often the same moment as the thumbnail):

   ```bash
   python3 -m tools.paper_film cover FILE.mp4 /home/iiii/Downloads/<title-in-dashes>.png --at 325.77
   ```

   It refuses to finish unless the PNG is pixel-identical (within 2 levels) to that frame of the film.
6. Report both paths, the frame number and time of each, the crop and the look. Offer the second choice. The
   owner decides; a thumbnail already on YouTube is replaced only when the owner says which one to use.

## What the grade does (and does not)

Contrast is raised only below the highlights, so flames, wings and lit paper keep their drawing; shadows are
tinted slightly cool and lights slightly golden; saturation rises a little; bright areas spill a soft bloom;
the corners darken; paper edges are sharpened. It never adds, removes or moves anything in the picture.
