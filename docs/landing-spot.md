# Landing-spot estimate: decision

**Decision: landing spots are not estimated. The utility heatmap shows cast origins; hotspot markers can also show the caster's mean facing direction.**

## What the docs give us

Per cast (supplement README): caster position (cm), aim direction `view` (unit vector, 3D), velocity, a quality flag. The pipeline uses the supplement's position and horizontal view, not a landing position. The supplement README suggests two routes: "projecting the aim ray, or … a per-ability throw model fitted to damage events in GRID".

## Why the simple version is not defensible

An aim-ray projection needs a distance, and the distance depends on the ability: some are instant and travel a fixed range, some are thrown on an arc and stop at the first surface, some are placed at the caster's feet, some are dashes. We would need, per ability id:

- its type (instant / projectile / placed-here / self),
- its range or throw speed,
- whether walls stop it.

The current category configuration lists many ability IDs, but does not supply these per-ability physics. Choosing a single fixed distance would put dots on the map that look like data and are really an invented number. For a coach-facing tool that is worse than leaving it out.

## What was built instead

For each utility hotspot, the pipeline computes the mean horizontal facing direction and its consistency (resultant length) from casts with a usable view. The page shows an arrow and "usually facing" only when the rounded consistency is ≥ 0.6 and the spot passes the relevant display thresholds. This describes facing, not the direction or distance the ability travelled; a consistent mean can still be based on few views.

## What would make a landing estimate defensible (after registration)

1. Review the configured ability IDs and classify each as instant / projectile / placed / self from the game's public ability descriptions.
2. For an ability confirmed to be placed at the caster's feet, use the cast position as an approximate placement, allowing for position sampling error.
3. For projectiles, investigate whether independent anchors are available (e.g. an attributable damage event or a later state with the ability's position); fit a throw model per ability and report the error on held-out casts.
4. Only ship an estimate for abilities where the held-out error is small relative to a heatmap cell, and mark the rest "origin only". Cell dimensions depend on the game bounds and the 16×16 grid; they are not a fixed distance.

This is listed under "what's next" in the Devpost write-up, not claimed as done.
