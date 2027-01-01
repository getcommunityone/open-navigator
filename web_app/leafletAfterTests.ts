/**
 * The map library reads `window` as soon as it loads. Our maps load lazily, so in a test without a browser window it can load
 * after the test has passed, and the rejection nobody waits for fails the whole run (#5972). Only that one error is let go: a
 * test that needs the map still fails on its own assertion.
 */
export function isLeafletWithoutWindow(error: { message?: string; stack?: string }): boolean {
  return error.message === 'window is not defined' && /[\\/]node_modules[\\/]leaflet[\\/]/.test(error.stack ?? '')
}
