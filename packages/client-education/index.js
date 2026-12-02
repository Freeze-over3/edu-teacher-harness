/**
 * Host half of the education UI plugin.
 *
 * The plugin is browser-only: the Host needs to resolve the package, but it
 * contributes no server rows. Data arrives through the bridge route
 * (`/edu/api/...`), which the Host owns together with the teacher token.
 */

/** No host-side behavior. */
export function apply() {}
