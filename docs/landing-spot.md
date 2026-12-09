# Landing-spot estimate: decision

**Decision: not implemented. The heatmaps show where a cast started and which way the caster faced, nothing more.**

## What the docs give us

Per cast (supplement README): caster position (cm), aim direction `view` (unit vector, 3D), velocity, a quality flag. GRID itself records that an ability was used and when, not where it ended up. The supplement README says so directly and suggests two routes: "projecting the aim ray, or … a per-ability throw model fitted to damage events in GRID".

## Why the simple version is not defensible

An aim-ray projection needs a distance, and the distance depends on the ability: some are instant and travel a fixed range, some are thrown on an arc and stop at the first surface, some are placed at the caster's feet, some are dashes. We would need, per ability id:

- its type (instant / projectile / placed-here / self),
- its range or throw speed,
- whether walls stop it.

None of that is in the starter docs. The ability ids themselves are not known yet (only `toxic-screen` appears). Choosing a single fixed distance would put dots on the map that look like data and are really an invented number. For a coach-facing tool that is worse than leaving it out.

## What was built instead

The one thing the data supports honestly: **the aim direction**. For each hotspot the mean facing direction and how consistent it was (resultant length). It answers "which way do they usually face when they throw this from here", with no distance assumption, and it is shown only when consistency ≥ 0.6.

## What would make a landing estimate defensible (after registration)

1. Get the ability ids (`scout-brief list-abilities`) and classify each as instant / projectile / placed / self from the game's public ability descriptions.
2. For placed-at-feet abilities the cast position *is* the placement; nothing to estimate.
3. For projectiles, fit a throw model per ability from the cases where GRID gives an independent anchor (e.g. a damage event from that ability, or a later full state with a position), and report the error on held-out casts.
4. Only ship an estimate for abilities where the held-out error is small relative to a heatmap cell (≈ 6 m), and mark the rest "origin only".

This is listed under "what's next" in the Devpost write-up, not claimed as done.
