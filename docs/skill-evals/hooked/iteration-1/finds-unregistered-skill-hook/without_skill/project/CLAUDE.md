# releasekit

Small CLI that cuts releases for our npm packages.

- `npm test` runs the unit tests. `npm run lint` runs eslint.
- Releases go out with `npm publish` from `main`, after a `git tag vX.Y.Z`.
- During a release freeze (see the `release-freeze` skill) nothing is published.
