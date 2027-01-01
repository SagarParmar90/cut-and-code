// Draw each approved panel here. Panel numbers match the storyboard: data-p="1" and case 1 are panel 1.
// Read references/scenes.md first. Until a panel has its own case, basic() shows the speaker and the on-screen words.
export const css = ``;
export const layers = {
  back: ``,   // behind the speaker
  mid: ``,    // between the background and the cut-out person (needs "matte": true in plan.json)
  front: ``,  // in front of everything except captions
};
export async function setup(a) {}
export function draw(f, a) {
  switch (f.no) {
    default: a.basic(f);
  }
}
