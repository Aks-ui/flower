# 🌹 The Rose That Waits

A single interactive rose you can send to someone. Hold the button to water her,
and she grows — sprout, stem, bud, and finally a full bloom, while the sky behind
her warms from midnight to dawn.

She's saved in the browser, so she's still there when your girlfriend comes back —
and a little thirsty if it's been a few days. She never dies, no matter how long
you leave her.

Everything is in one file: `index.html`. No build step, no dependencies, no
network calls.

## Making it yours

**The letter.** Open `index.html`, scroll to the `EDIT ME` block near the bottom,
and write whatever you actually want to say:

```js
const LETTER = {
  title: "I made you something that grows.",
  body: [
    "First paragraph...",
    "Second paragraph..."
  ],
  signOff: "yours, always"
};
```

**Her name.** Add it to the end of the link — no code needed:

```
...?for=Ana&from=Sam
```

`for` shows up as "Planted for **Ana**" at the top, and `from` signs the letter.

## Sending it to her

Any static host works. The quickest is GitHub Pages:

1. Push this repo to GitHub
2. **Settings → Pages → Source: `main` branch, `/root`**
3. Send her the link it gives you, with `?for=Her%20Name` on the end

It works on phones — that's what it was designed for.

## What she can do

| | |
|---|---|
| **Hold to water** | The main thing. Fills the water meter and grows her. |
| **Tap the rose** | She shimmers and says something back. |
| **Come back later** | She'll be thirsty. Water her again. |
| **Full bloom** | A wax seal appears with a letter inside. |
| **Start her over** | Back to a seed, if she wants to grow it again. |

Respects `prefers-reduced-motion`, works with a keyboard, and reads correctly
with a screen reader.
