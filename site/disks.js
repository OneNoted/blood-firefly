export const PROGRAM_WINDOW = 0xc00;

export const DISKS = {
  boat: {
    program: "plot",
    files: [
      { name: "plot.wick", source: "programs/plot.wick", install: "plot", first: "fn line(" },
      { name: "path", source: "programs/sail.path", put: "path" },
    ],
    script: ["led", "run plot"],
  },
  snake: {
    program: "snake",
    files: [{ name: "snake.ff", source: "programs/snake.ff", bare: true, first: "move:" }],
    script: [],
  },
  glider: {
    program: "glide",
    files: [{ name: "life.wick", source: "programs/life.wick", install: "glide" }],
    script: Array(16).fill("run glide"),
  },
  notes: {
    program: "edit",
    files: [
      { name: "edit.wick", source: "programs/edit.wick", install: "edit" },
      { name: "note", source: "programs/note.txt", put: "note" },
    ],
    script: ["run edit", "note", "p"],
  },
  own: {
    program: "wink",
    files: [{ name: "wink.wick", source: "programs/wink.wick", install: "wink" }],
    script: ["run wink"],
  },
};
