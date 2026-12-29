/**
 * engine-parts.js
 * Part catalogue for the UAV turboprop model.
 *
 *   id       stable key, also used to bind live telemetry
 *   name     label text
 *   anchor   [x,y,z] point on the model the leader line touches
 *   label    [x,y,z] point the label floats at
 *   explode  [x,y,z] direction the part travels in exploded view
 *   info     detail panel copy
 *   group    colour band: intake | compression | hot | drive | aux
 *
 * The model runs along the X axis: nose at -4.6, exhaust at +4.6.
 */
window.UAV_ENGINE_PARTS = [
  {
    id: 'propeller_blade',
    name: 'Propeller Blade',
    anchor: [-3.6, 2.2, 0],
    label: [-6.2, 3.4, 0],
    explode: [-2.2, 0, 0],
    group: 'intake',
    info: 'Six twisted composite blades. Pitch is set by the hub actuator to hold commanded RPM as airspeed changes. Tip erosion and 1x/6x shaft harmonics are the signals to watch.'
  },
  {
    id: 'spinner',
    name: 'Nose Cone',
    anchor: [-4.4, 0.35, 0],
    label: [-6.6, 1.5, 0],
    explode: [-3.0, 0, 0],
    group: 'intake',
    info: 'Aerodynamic fairing over the hub. Smooths inflow into the intake and throws ice clear of the duct lip.'
  },
  {
    id: 'propeller_hub',
    name: 'Propeller Hub',
    anchor: [-3.5, -0.7, 0],
    label: [-6.4, -1.9, 0],
    explode: [-1.6, 0, 0],
    group: 'drive',
    info: 'Carries the blade root bearings and the pitch-change mechanism. Loss of hub oil pressure shows up first as sluggish pitch response.'
  },
  {
    id: 'inlet_duct',
    name: 'Inlet Duct',
    anchor: [-2.35, 1.1, 0],
    label: [-4.6, 2.6, 0],
    explode: [-0.9, 0.3, 0],
    group: 'intake',
    info: 'Diffuses incoming air and drops its velocity before the first compressor stage. Six radial struts carry the front bearing load. Foreign object damage here travels downstream fast.'
  },
  {
    id: 'gearbox',
    name: 'Reduction Gearbox',
    anchor: [-2.5, -1.15, 0],
    label: [-4.9, -3.0, 0],
    explode: [-0.6, -1.4, 0],
    group: 'drive',
    info: 'Steps turbine shaft speed down to propeller speed. Gear tooth wear shows as sidebands around the mesh frequency in the vibration spectrum.'
  },
  {
    id: 'lp_compressor',
    name: 'Low-Pressure Compressor',
    anchor: [-1.2, 1.05, 0],
    label: [-2.8, 3.2, 0],
    explode: [0, 1.5, 0],
    group: 'compression',
    info: 'Five axial stages of first-stage compression. Dust fouling lifts inlet temperature and quietly eats away thrust margin.'
  },
  {
    id: 'hp_compressor',
    name: 'High-Pressure Compressor',
    anchor: [0.25, 0.95, 0],
    label: [-0.3, 3.4, 0],
    explode: [0, 1.7, 0],
    group: 'compression',
    info: 'Raises pressure to combustor entry conditions. Surge margin shrinks as blade tip clearances open up with cycles.'
  },
  {
    id: 'fuel_injector',
    name: 'Fuel Injector',
    anchor: [1.2, -1.0, 0],
    label: [0.6, -3.2, 0],
    explode: [0, -1.5, 0],
    group: 'hot',
    info: 'Eight nozzles atomise fuel into the combustor. A coking nozzle skews the exit temperature pattern and burns turbine blades unevenly.'
  },
  {
    id: 'combustion_chamber',
    name: 'Combustion Chamber',
    anchor: [1.9, 1.05, 0],
    label: [2.3, 3.3, 0],
    explode: [0, 1.9, 0],
    group: 'hot',
    info: 'Where fuel burns at roughly constant pressure. Liner cracking is the dominant life-limiting damage mode in this zone.'
  },
  {
    id: 'hp_turbine',
    name: 'High-Pressure Turbine',
    anchor: [2.85, 0.95, 0],
    label: [4.8, 2.4, 0],
    explode: [0.8, 1.2, 0],
    group: 'hot',
    info: 'Extracts work to drive the HP compressor. Runs closest to material limits, so creep and thermal fatigue accumulate here first.'
  },
  {
    id: 'lp_turbine',
    name: 'Low-Pressure Turbine',
    anchor: [3.5, -0.95, 0],
    label: [5.0, -2.1, 0],
    explode: [1.4, -1.0, 0],
    group: 'hot',
    info: 'Drives the propeller shaft through the gearbox. Efficiency loss here reads on the dashboard as rising fuel flow for the same power.'
  },
  {
    id: 'exhaust_nozzle',
    name: 'Exhaust Nozzle',
    anchor: [4.4, 0.75, 0],
    label: [6.4, 1.3, 0],
    explode: [2.6, 0, 0],
    group: 'hot',
    info: 'Accelerates exhaust gas to produce residual thrust. Exhaust gas temperature measured here is the primary health trend signal.'
  },
  {
    id: 'accessory_drive',
    name: 'Accessory Drive',
    anchor: [1.4, -1.25, 0.6],
    label: [3.4, -3.3, 0],
    explode: [0, -1.8, 0.8],
    group: 'aux',
    info: 'Tower shaft driving the fuel pump, oil pump and generator off the HP spool.'
  },
  {
    id: 'lubrication_system',
    name: 'Lubrication System',
    anchor: [-0.7, -1.2, 0.65],
    label: [-2.4, -3.3, 0],
    explode: [0, -1.6, 0.9],
    group: 'aux',
    info: 'Supplies and scavenges oil for every bearing chamber. Metal particles in the scavenge filter are the earliest bearing failure indicator.'
  },
  {
    id: 'fuel_system',
    name: 'Fuel System',
    anchor: [-0.2, 1.25, 0.6],
    label: [-2.0, 3.4, 0],
    explode: [0, 1.6, 0.9],
    group: 'aux',
    info: 'Meters fuel flow against the power lever command and the current altitude and temperature schedule.'
  },
  {
    id: 'cooling_system',
    name: 'Cooling System',
    anchor: [2.4, 1.3, 0.6],
    label: [6.0, 3.2, 0],
    explode: [0, 1.8, 0.9],
    group: 'aux',
    info: 'Bleeds compressor air over turbine discs and blade roots to hold metal temperature below the creep threshold.'
  },
  {
    id: 'bearings',
    name: 'Main Bearings',
    anchor: [-1.7, -0.3, 0],
    label: [-3.6, -3.4, 0],
    explode: [0, 0, 0],
    group: 'drive',
    info: 'Support the rotating spools. Bearing defect frequencies feed straight into the remaining useful life estimate.'
  }
];
