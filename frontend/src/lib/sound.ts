"use client";

type WindowWithWebkitAudio = Window & { webkitAudioContext?: typeof AudioContext };

let ctx: AudioContext | null = null;

function play(freq: number, duration: number, type: OscillatorType = "sine", volume = 0.035) {
  try {
    if (typeof window === "undefined") return;
    const Ctor = window.AudioContext || (window as WindowWithWebkitAudio).webkitAudioContext;
    if (!Ctor) return;
    ctx = ctx || new Ctor();
    if (ctx.state === "suspended") void ctx.resume();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime);
    gain.gain.setValueAtTime(volume, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + duration);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + duration);
  } catch {
    // sonido opcional
  }
}

export const uiSound = {
  click: () => play(520, 0.06, "sine", 0.025),
  send: () => play(660, 0.08, "triangle", 0.03),
  receive: () => {
    play(740, 0.08, "sine", 0.03);
    setTimeout(() => play(920, 0.09, "sine", 0.025), 90);
  },
  success: () => {
    play(660, 0.07, "sine", 0.03);
    setTimeout(() => play(880, 0.1, "sine", 0.03), 80);
  },
};
