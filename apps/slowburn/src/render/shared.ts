/** Every uniform more than one shader reads. Materials reference these objects by identity, so one write reaches all. */
import { Matrix4, Vector2, Vector3, Vector4, type IUniform, type Texture } from 'three';
import { CFG, ENV_MAX, LAYER_COUNT } from './config';

const v4 = (n: number): Vector4[] => Array.from({ length: n }, () => new Vector4());
const u = <T>(value: T): { value: T } => ({ value });

export function createShared(dynamicLights: number) {
  return {
    /* contract */
    uTime: u(0),
    uRealTime: u(0),
    uBurn: u(0),
    uTimeScale: u(1),
    tDepth: u<Texture | null>(null),
    uDepthParams: u({ x: 0.08, y: 200 }),
    uResolution: u({ x: 1, y: 1 }),
    tProbeR: u<Texture | null>(null),
    tProbeG: u<Texture | null>(null),
    tProbeB: u<Texture | null>(null),
    tProbeGroups: u<Texture | null>(null),
    uProbeMin: u(new Vector3()),
    uProbeSize: u(new Vector3(1, 1, 1)),
    uGroupColors: u([new Vector3(), new Vector3(), new Vector3()]),
    /* renderer only */
    uBeat: u(0),
    uGroupTint: u(v4(3)),
    tNeon: u<Texture | null>(null),
    tLightmap: u<Texture | null>(null),
    tGroupmap: u<Texture | null>(null),
    uLmRange: u(new Vector4(1, 1, 1024, 1 / 1024)),
    tAlbedo: u<Texture | null>(null),
    tNrm: u<Texture | null>(null),
    uLayers: u(v4(LAYER_COUNT)),
    uSlots: u(new Float32Array(LAYER_COUNT)),
    tNoise: u<Texture | null>(null),
    tRipple: u<Texture | null>(null),
    tSign: u<Texture | null>(null),
    uWet: u(new Vector4(CFG.wet.scale, CFG.wet.puddles, 0, 0)),
    uGrime: u(new Vector4(CFG.grime.variation, CFG.grime.streaks, CFG.grime.scale, CFG.grime.foot)),
    uSpec: u(new Vector4(CFG.spec.environment, CFG.spec.occlusion, CFG.spec.glint, CFG.spec.mirrorBoost)),
    uFog: u(new Vector4(0, 0, 0, 0)),
    tShadow: u<Texture | null>(null),
    uKeyMatrix: u(new Matrix4()),
    uKeyPos: u(new Vector4(0, 0, 0, -1)),
    uKeyDir: u(new Vector4(0, -1, 0, 0)),
    uKeyColor: u(new Vector4(0, 0, 0, 1)),
    uKeyParams: u(new Vector4(0.1, 10, 0, 0)),
    uDlPos: u(v4(dynamicLights)),
    uDlColor: u(v4(dynamicLights)),
    uDlCount: u(0),
    tEnv: u<Texture | null>(null),
    uEnvPos: u(v4(ENV_MAX)),
    uEnvMin: u(v4(ENV_MAX)),
    uEnvMax: u(v4(ENV_MAX)),
    uEnvCount: u(0),
    tGround: u<Texture | null>(null),
    uGround: u(new Vector4(0, 0, 1, 1)),
    uGroundY: u(new Vector2(0, 0)),
    tRefl: u<Texture | null>(null),
    uRefl: u(new Vector4(0, 0, CFG.mirror.distortion, CFG.mirror.levels - 1)),
    uReflSize: u(new Vector4(1, 1, 1, 1)),
    uReflView: u(new Vector2(1, 1)),
    uCapture: u(0),
    uDebug: u(0),
    uSkyLow: u(new Vector4(0.03, 0.02, 0.05, 1)),
    uSkyHigh: u(new Vector4(0.004, 0.005, 0.012, 0)),
    uLamps: u(v4(6)),
    uGlowGain: u(CFG.body.propGlow),
    uStruck: u(CFG.body.flash),
    tBones: u<Texture | null>(null),
    tRows: u<Texture | null>(null),
    uRim: u(new Vector4(CFG.body.rim, CFG.body.rimWidth, CFG.body.rimFloor, CFG.body.wrap)),
    uBody: u(new Vector4(CFG.body.environment, CFG.body.lift, CFG.body.glint, CFG.body.coat)),
  };
}
export type Shared = ReturnType<typeof createShared>;
export const asUniforms = (s: Shared): Record<string, IUniform> => s as unknown as Record<string, IUniform>;
