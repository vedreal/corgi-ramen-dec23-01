# Corgi Astronaut Ramen — design notes

Rubric (in order): 1) full scene readable — cheerful corgi, tiny astronaut
suit, zero gravity, window overlooking Earth, instant ramen + chopsticks;
2) funny moment; 3) corgi charm; 4) visual craft; 5) inventiveness / one
whole scene. Dog, noodle cup and Earth must be findable at a glance.

## Draft compositions scored against the rubric

A. Portrait poster: corgi centred, Earth window behind head like a halo,
cup at bottom. Scene reads, but window/Earth hide behind the helmet and
the slurp is short. Funny 3/5, charm 4/5, craft 3/5.

B. Diagonal float (CHOSEN): big round window top-right with Earth curve
inside it; corgi large centre-left, tilted as if drifting, helmet bubble,
tiny suit, legs kicking; ramen cup floating lower-right, chopsticks in one
paw, a long wavy noodle strand looping from cup to mouth, extra strands,
broth droplets, egg and narutomaki escaping in zero-g, one noodle loop
orbiting the helmet. Every rubric element big and separate; the escaping
food is the joke. Funny 5/5, charm 5/5, craft 4/5, inventive 4/5.

C. Close-up face filling frame, cup tiny in corner. Charm high but suit,
window, Earth and zero-g all shrink — fails criterion 1 ordering. Rejected.

## Build choices
- Pure standard library renderer (own rasteriser + PNG encoder, 2x
  supersampling): no Pillow needed in the grader sandbox.
- Bold dark outlines, flat colour, warm corgi against deep navy cabin so
  the dog pops at thumbnail size; Earth saturated blue/green in window.
- Small wall sign text only ("RAMEN > GRAVITY"); cup labelled RAMEN so the
  food reads instantly. No judge-addressed text.
