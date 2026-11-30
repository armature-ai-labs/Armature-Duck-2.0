export const PAGES = {
  overview: ['Equipment overview', 'Equipment status and next steps.', 'home'],
  remote: ['Remote control and motion', 'Remote control, recording and controller.', 'remote'],
  sensing: ['Speech and Vision', 'Picture, Distance and Voice.', 'camera'],
  devices: ['Device Management', 'Calibration, Maintenance and Diagnostics.', 'device'],
  models: ['Model Center', 'Manage models by action usage.', 'layers'],
  logs: ['Operation log', 'Export running records and diagnostics.', 'log'],
  settings: ['System settings', 'Connections, Preferences and Software Maintenance.', 'settings'],
};
const DEFAULTS = {remote:'control', sensing:'camera', devices:'servos', models:'library', settings:'network'};
const SECTIONS = {remote:['control','recording','gamepad'], sensing:['camera','tof','voice','audio'], devices:['servos','imu','diagnostics'], models:['library','bindings','profile'], settings:['network','account','ai','battery','updates','display']};
const LEGACY = {'/':'/overview', '/pad':'/remote/control', '/servos':'/devices/servos', '/imu':'/devices/imu', '/camera':'/sensing/camera', '/tof':'/sensing/tof', '/voice':'/sensing/voice'};

export function normalizeRoute(raw = '/') {
  const path = String(raw).replace(/^#/, '').split('?')[0].replace(/\/$/, '') || '/';
  if (LEGACY[path]) return LEGACY[path];
  const [page, section] = path.replace(/^\//, '').split('/');
  if (!PAGES[page]) return '/overview';
  if (!SECTIONS[page]) return '/' + page;
  return `/${page}/${SECTIONS[page].includes(section) ? section : DEFAULTS[page]}`;
}

// Keep the backend's route-based ownership and voice authorization intact.
export function serverRoute(raw) {
  const [page, section] = normalizeRoute(raw).slice(1).split('/');
  if (page === 'overview') return '/';
  if (page === 'remote') return '/pad';
  if (page === 'devices') return section === 'servos' ? '/servos' : section === 'imu' ? '/imu' : '/logs';
  if (page === 'sensing') return section === 'audio' ? '/pad' : '/' + section;
  if (page === 'models') return '/settings'; // Model profiles need the original tune subscription.
  return '/' + page;
}

export function routeInfo(raw) {
  const route = normalizeRoute(raw), [page, section] = route.slice(1).split('/');
  return {route, page, section, title:PAGES[page][0], description:PAGES[page][1]};
}

export const SEARCH = [
  ...Object.entries(PAGES).map(([path,[label]])=>['/' + path,label]),
  ['/overview','First start · From inspection to first step'],
  ['/devices/servos','Servo calibration · Zero reference, hold and neutral'],
  ['/devices/imu','IMU · Orientation and stance calibration'],
  ['/devices/diagnostics','Bus and operational diagnostics'],
  ['/remote/recording','Recording and Action Library'], ['/remote/gamepad','Handle pairing and emergency stop test'],
  ['/sensing/voice','Press and hold to speak'], ['/sensing/audio','Robot monitoring and music'],
  ['/models/bindings','Controller button mapping'], ['/models/profile','Machine files and parameters'],
  ['/settings/network','WiFi, Hotspot and device address'], ['/settings/account','Account and SSH'],
  ['/settings/ai','AI Connect'], ['/settings/battery','Battery and Voltage Calibration'],
  ['/settings/updates','Software Update and Recovery'], ['/settings/display','Show and About'],
];
