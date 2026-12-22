/** The least a frame needs to reach the canvas: exposure and a tone map. Used until src/render/post is there, or if it fails. */
import type { WebGLRenderTarget, WebGLRenderer } from 'three';
import type { PostApi, PostInputs, Quality } from '../core/contracts';
import type { Gfx, Pass } from './gfx';
import * as P from './glsl/passes';

export class PlainPost implements PostApi {
  private readonly tone: Pass;
  constructor(private readonly gfx: Gfx) {
    this.tone = gfx.pass('tone', P.TONEMAP, { tSrc: { value: null }, uExposure: { value: 1 }, uFade: { value: 1 } });
  }
  resize(): void {}
  volumetrics(_i: PostInputs, _t: WebGLRenderTarget): void {}
  finish(i: PostInputs): void {
    const u = this.tone.uniforms;
    u.tSrc!.value = i.color;
    u.uExposure!.value = i.look.exposure;
    u.uFade!.value = 1 - i.look.fade;
    this.gfx.runToCanvas(this.tone);
  }
  dispose(): void {
    this.tone.dispose();
  }
}
export type PostModule = { createPost(gl: WebGLRenderer, q: Quality): PostApi };
