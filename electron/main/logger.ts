import log from 'electron-log';
import path from 'node:path';
import appData from 'appdata-path';

export function initLogger(): void {
  const logDir = path.join(appData('Glance'), 'Glance', 'logs');
  log.transports.file.resolvePathFn = () => path.join(logDir, 'glance-desktop.log');
  log.transports.file.level = 'info';
  log.transports.console.level = process.env.NODE_ENV === 'development' ? 'debug' : 'info';
  log.info('[Glance Desktop] Logger initialized.');
}

export function getLogsDir(): string {
  return path.join(appData('Glance'), 'Glance', 'logs');
}

export default log;
