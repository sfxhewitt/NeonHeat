# iPhone crash: what is known (22 Dec 2026)

- Owner's phone (6.9 inch): "A problem repeatedly occurred", then `null is not an object (getShaderPrecisionFormat)`.
- Same error word for word in Safari on a simulated iPhone 17 Pro Max, at every quality level (`.github/workflows/slowburn-iphone.yml`, push to `iphone/**`).
- Order of events: the first level is loading, the WebGL context is lost, `onStuck` reloads the page after 6 s, and the fresh page is refused a context.
- The simulator's Mac has 7 GB and was full at that moment, so memory there does not prove memory on the phone.

To do
1. Wire up `src/core/guard.ts` (written, not connected): remember how far a start got, start lighter after a death, never reload in a loop.
2. `pickTier` forces `max` on 956 point iPhones. Start at `mid` and let the player raise it.
3. Material textures: one at a time, reusing the staging pictures. Now about 300 MB is made and freed in a burst.
4. `compile()` runs before `reg.use('main')`, so three.js builds a 70 kB stock material nobody uses.
5. The ASTC self-test fails on Apple graphics in the simulator (error 0.059), so textures stay four times as big. Find out why.
6. A retry and a plain message when no context can be had.
