#!/usr/bin/env node
const [, , command = "help"] = process.argv;
const commands = {
  help: () => console.log("usage: releasekit <bump|notes|publish>"),
  bump: () => console.log("bumping version"),
  notes: () => console.log("writing release notes"),
  publish: () => console.log("publishing"),
};
(commands[command] || commands.help)();
