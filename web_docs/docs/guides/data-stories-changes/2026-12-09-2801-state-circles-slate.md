---
title: National location circles match the state map's circles
description: On the national locations map, each state's count is the same solid slate circle a state's map uses for nearby sites, not teal.
---

# National location circles match the state map's circles

Issue #2801 (owner, 9 December 2026).

On the home page's national map with Data center locations on, each state's site count was a teal, slightly see-through circle. After a click on a state, nearby sites were counted in a solid slate circle with a white ring and a shadow. The two looked like different things, and the teal read as "for" under the [map colour rule](../../development/map-colour-rule.md).

Both are now drawn the same way: solid slate (`#354F52`), a white ring, a soft shadow and a white number. Each state's circle is still sized by its count. The key's swatch takes the same colour. The shelter and job center maps share these circles, so they change too.
