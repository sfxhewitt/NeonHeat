import type { LevelId } from '../../core/contracts';
import choir from './choir.avif';
import helipad from './helipad.avif';
import lantern from './lantern.avif';
import tower from './tower.avif';

/** 1280 x 720 pictures. `at` is the horizontal centre of interest, in percent, for tall crops. */
export const ART: Record<LevelId, { src: string; at: number }> = {
  lantern: { src: lantern, at: 50 }, choir: { src: choir, at: 50 }, tower: { src: tower, at: 55 }, helipad: { src: helipad, at: 52 }, testroom: { src: tower, at: 55 },
};
