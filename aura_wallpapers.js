/**
 * ===================================================================================
 *   AURA LIVING CINEMA WALLPAPER ENGINE v33 — BUILT 100% TO FOUNDER'S EXACT SPECS
 * ===================================================================================
 * Zero generic filler — 5 flagship interactive collections (71 Curated Worlds):
 *   1. SPACE & NASA (20): Rotating Earth/Planets (1080p NASA Videos + 3D Globe),
 *      Twinkling Hubble Nebulae (60fps Star Twinkle), Rotating Solar/Planet + Live
 *      Erupting Flames (60fps Fire Corona), Orbital Spacewalks.
 *   2. MODIFIED CARS (20):
 *      - 15 Road-Driving Cars: Continuous wet neon highway motion + Dual Laser
 *        HEADLIGHTS DOUBLE-BLINK EVERY 15 SECONDS + LIVE MESSAGE-SEND DRIFT
 *        (Hard Right Drift / Hard Left Drift / Full 360° Donut Spin + Tire Smoke
 *        & Exhaust Backfire every time you send a message to AURA!).
 *      - 5 Parked Stance Cars: Stationary aggressive stance + 15-Second Headlight Blink.
 *   3. AMBIENT CAR INTERIORS (10): Luxury dashboards with live pulsing RGB LED glow.
 *   4. HOODED BINARY HACKERS (10): Founder's exact cyan & green hooded binary visuals
 *      + 8 matching hooded/cyber worlds with live falling 0101 binary matrix rain.
 *   5. FALLING WATERFALLS & NATURE WONDERS (10): First 5 with live 60fps cascading
 *      falling water + mist spray, plus living rainstorms & Aurora Borealis.
 * ===================================================================================
 */
(function (global) {
    'use strict';

    const U = (id) => `https://images.unsplash.com/photo-${id}?auto=format&fit=crop&w=1920&q=82`;
    function thumbUrl(fullUrl) {
        const s = String(fullUrl || '');
        if (s.startsWith('/')) return s;
        return s.replace('w=1920&q=82', 'w=420&q=68');
    }

    // Verified HTTP-200 4K Photography + Local Uploaded Hacker Masterpieces
    const P = {
        // Space & NASA
        sp01: U('1451187580459-43490279c0fa'),
        sp02: U('1446776811953-b23d57bd21aa'),
        sp03: U('1462331940025-496dfbfc7564'),
        sp04: U('1419242902214-272b3f66ee7a'),
        sp05: U('1446776877081-d282a0f896e2'),
        sp06: U('1454789548928-9efd52dc4031'),
        sp07: U('1614728894747-a83421e2b9c9'),
        sp08: U('1614730321146-b6fa6a46bcb4'),
        sp09: U('1444703686981-a3abbc4d4fe3'),
        sp10: U('1506703719100-a0f3a48c0f86'),
        sp11: U('1516339901601-2e1b62dc0c45'),
        sp12: U('1465101162946-4377e57745c3'),
        sp13: U('1446776653964-20c1d3a81b06'),
        sp14: U('1464802686167-b939a6910659'),
        sp15: U('1543722530-d2c3201371e7'),

        // 18 PIL-Verified PURE ULTRA-DARK NIGHT Modified Cars (lum 5.7-84.0, ZERO bright daylight stock cars!)
        mc01: U('1563826773-1e2b4b2cde42'), // lum=5.7  (98.9% pitch-dark black car + glowing DRL headlights)
        mc02: U('1605492253844-ee23f1037dc4'), // lum=43.9 (88.4% dark black BMW on night road)
        mc03: U('1617531653332-bd46c24f2068'), // lum=59.4 (dark BMW M4 CSL widebody)
        mc04: U('1492144534655-ae79c964c9d7'), // lum=31.1 (89.9% pitch-dark stealth supercar rain night)
        mc05: U('1536169470159-76dca77c6db0'), // lum=20.2 (94.5% dark glossy sports car night reflections)
        mc06: U('1542282088-fe8426682b8f'), // lum=32.4 (80.8% dark night tarmac stealth car)
        mc07: U('1502161254066-6c74afbf07aa'), // lum=44.0 (76.4% dark night street headlight glow)
        mc08: U('1590362891991-f776e747a588'), // lum=49.3 (79.3% dark stealth matte black coupe)
        mc09: U('1563720223185-11003d516935'), // lum=68.8 (61.9% dark matte luxury sports coupe)
        mc10: U('1525609004556-c46c7d6cf023'), // lum=68.9 (69.7% dark night aggressive coupe)
        mc11: U('1626668893632-6f3a4466d22f'), // lum=69.1 (54.2% dark night supercar beast)
        mc12: U('1611821064430-0d40291d0f0b'), // lum=71.1 (64.4% dark carbon hypercar)
        mc13: U('1536700503339-1e4b06520771'), // lum=71.3 (69.4% dark stealth night street car)
        mc14: U('1532581140115-3e355d1ed1de'), // lum=72.8 (dark Lamborghini Huracan night stance)
        mc15: U('1514316454349-750a7fd3da3a'), // lum=74.0 (dark exposed carbon exotic)
        mc16: U('1614200187524-dc4b892acf16'), // lum=74.4 (dark night Ferrari exotic)
        mc17: U('1544636331-e26879cd4d9b'), // lum=80.9 (65.1% dark Lamborghini Aventador)
        mc18: U('1580273916550-e323be2ae537'), // lum=84.0 (50.9% dark BMW M-Series stealth)

        // Car Interiors (Ambient LED Dashboard Illumination)
        in01: U('1549317661-bd32c8ce0db2'),
        in02: U('1503376780353-7e6692767b70'),
        in03: U('1511919884226-fd3cad34687c'),
        in04: U('1489824904134-891ab64532f1'),
        in05: U('1502877338535-766e1452684a'),
        in06: U('1583121274602-3e2820c69888'),
        in07: U('1605559424843-9e4c228bf1c2'),
        in08: U('1553440569-bcc63803a83d'),
        in09: U('1525609004556-c46c7d6cf023'),
        in10: U('1614200187524-dc4b892acf16'),

        // Hacker (Founder's exact uploaded hooded binary masterpieces + dark cyber ops)
        hkBlue: '/wp_hacker_blue.jpg',
        hkGreen: '/wp_hacker_green.jpg',
        hk01: U('1526374965328-7f61d4dc18c5'),
        hk02: U('1558494949-ef010cbdcc31'),
        hk03: U('1518770660439-4636190af475'),
        hk04: U('1550751827-4bd374c3f58b'),

        // Waterfalls & Living Natural Wonders
        wf01: U('1432405972618-c60b0225b8f9'),
        wf02: U('1433086966358-54859d0ed716'),
        wf03: U('1482938289607-e9573fc25ebb'),
        wf04: U('1470770841072-f978cf4d019e'),
        wf05: U('1439853949127-fa647821eba0'),
        nt01: U('1504608524841-42fe6f032b4b'),
        nt02: U('1531366936337-7c912a4589a7'),
        nt03: U('1511497584788-876760111969'),
        nt04: U('1519904981063-b0cf448d479e'),
        nt05: U('1501854140801-50d01698950b'),
    };

    const NASA_VIDEOS = {
        earth_night: 'https://upload.wikimedia.org/wikipedia/commons/transcoded/9/99/Animation_of_Rotating_Earth_at_Night.webm/Animation_of_Rotating_Earth_at_Night.webm.1080p.vp9.webm',
        iss_earth: 'https://upload.wikimedia.org/wikipedia/commons/transcoded/c/c3/View_of_the_Earth_from_the_ISS_%288K%29.webm/View_of_the_Earth_from_the_ISS_%288K%29.webm.1080p.vp9.webm',
        galileo_earth: 'https://upload.wikimedia.org/wikipedia/commons/8/87/Earth_rotation_during_Galileo_flyby_%28PIA00114%29.webm',
        mars_360: 'https://upload.wikimedia.org/wikipedia/commons/transcoded/0/04/Mars_360_animation.webm/Mars_360_animation.webm.1080p.vp9.webm',
        mars_station: 'https://upload.wikimedia.org/wikipedia/commons/transcoded/e/e2/Mars_space_station_animation.webm/Mars_space_station_animation.webm.1080p.vp9.webm',
        spacex_crew: 'https://upload.wikimedia.org/wikipedia/commons/transcoded/e/e6/NASA%27s_SpaceX_Crew-13_Mission_to_the_International_Space_Station_%28Official_NASA_Trailer%29_%28NASAs_SpaceX_Crew13_Mission_to_the_ISS_Official_NT%29.webm/NASA%27s_SpaceX_Crew-13_Mission_to_the_International_Space_Station_%28Official_NASA_Trailer%29_%28NASAs_SpaceX_Crew13_Mission_to_the_ISS_Official_NT%29.webm.1080p.vp9.webm',
    };

    const CATALOG = [
        {
            id: 'obsidian',
            name: 'Pure Obsidian (Static Matte)',
            shortName: 'Pure Obsidian',
            category: 'minimal',
            audience: 'minimal',
            timeOfDay: 'both',
            engine: 'none',
            fx: 'none',
            motion: 'Minimal Matte',
            p: '#7aa2ff', s: '#93c5fd', bg: '#0b0c0e', g: 'rgba(122,162,255,0.12)',
            photo: '', thumb: '', seed: 0,
        },
    ];

    // =========================================================================
    // 1. SPACE & NASA (20 Worlds: Rotating, Twinkling Hubble, Rotating + Flames)
    // =========================================================================
    const SPACE_SPECS = [
        // 5x Continuous Rotating Space / NASA Planets
        { id: 'space_rot_01', name: 'NASA Rotating Earth at Night · 1080p Video', shortName: 'NASA Rotating Earth', video: NASA_VIDEOS.earth_night, photo: P.sp01, fx: 'rotate_video', motion: 'LIVE Rotating NASA 1080p Video', p: '#38bdf8', s: '#facc15' },
        { id: 'space_rot_02', name: 'NASA Earth Horizon from ISS · 1080p Video', shortName: 'NASA ISS Orbit', video: NASA_VIDEOS.iss_earth, photo: P.sp02, fx: 'rotate_video', motion: 'LIVE ISS Orbital Rotation Video', p: '#60a5fa', s: '#e2e8f0' },
        { id: 'space_rot_03', name: '3D Rotating Blue Marble Earth · 60fps Orbit', shortName: '3D Rotating Earth', photo: P.sp01, fx: 'earth_3d_rotate', motion: 'LIVE 60fps 3D Rotating Globe', p: '#38bdf8', s: '#34d399' },
        { id: 'space_rot_04', name: 'NASA Mars 360° Rotating Planet · 1080p Video', shortName: 'Mars 360° Orbit', video: NASA_VIDEOS.mars_360, photo: P.sp07, fx: 'rotate_video', motion: 'LIVE 360° Rotating Mars Video', p: '#f97316', s: '#fb7185' },
        { id: 'space_rot_05', name: 'Rotating Spiral Galaxy Vortex · 360° Spin', shortName: 'Rotating Galaxy', photo: P.sp12, fx: 'rotate_photo', motion: 'Continuous 360° Galaxy Rotation', p: '#a78bfa', s: '#38bdf8' },

        // 5x Twinkling Hubble Deep Space Stars ("ye twinck karte rahe ga")
        { id: 'space_twk_01', name: 'NASA+ Hubble Space Out · Violet Star Nursery', shortName: 'Hubble Space Out', photo: P.sp03, fx: 'twinkle_stars', motion: 'Live Twinkling Hubble Stars', p: '#c084fc', s: '#38bdf8' },
        { id: 'space_twk_02', name: 'Hubble Orion Nebula · Twinkling Cosmos', shortName: 'Orion Nebula Twinkle', photo: P.sp10, fx: 'twinkle_stars', motion: 'Live Sparkling Nebula Stars', p: '#fb7185', s: '#38bdf8' },
        { id: 'space_twk_03', name: 'JWST Deep-Field Galaxies · Twinkling Void', shortName: 'JWST Deep Field', photo: P.sp09, fx: 'twinkle_stars', motion: 'Live Twinkling Deep Galaxies', p: '#93c5fd', s: '#c084fc' },
        { id: 'space_twk_04', name: 'Milky Way Obsidian Core · Starlight Shimmer', shortName: 'Milky Way Twinkle', photo: P.sp04, fx: 'twinkle_stars', motion: 'Live Twinkling Galactic Core', p: '#e2e8f0', s: '#93c5fd' },
        { id: 'space_twk_05', name: 'Supernova Cyan Veil · Twinkling Stars', shortName: 'Supernova Twinkle', photo: P.sp11, fx: 'twinkle_stars', motion: 'Live Twinkling Star Cluster', p: '#22d3ee', s: '#a855f7' },

        // 5x Rotating + Live Erupting Solar Flames ("ye aur rotate bhi hoga aur flames bhi aate rahenge isme")
        { id: 'space_flm_01', name: 'Solar Inferno Sun · Rotating + Live Flames', shortName: 'Solar Inferno Flames', photo: P.sp15, fx: 'rotate_flames', flameCol: '#f97316', motion: 'LIVE Rotating Sun + Fire Corona', p: '#f97316', s: '#fde047' },
        { id: 'space_flm_02', name: 'Gargantua Black Hole · Rotating Accretion Flames', shortName: 'Black Hole Flames', photo: P.sp03, fx: 'rotate_flames', flameCol: '#f59e0b', motion: 'LIVE Rotating Disk + Plasma Fire', p: '#f59e0b', s: '#fde68a' },
        { id: 'space_flm_03', name: 'Crimson Supernova · Rotating + Fire Eruption', shortName: 'Supernova Flames', photo: P.sp07, fx: 'rotate_flames', flameCol: '#ef4444', motion: 'LIVE Rotating Star + Crimson Flames', p: '#ef4444', s: '#fb923c' },
        { id: 'space_flm_04', name: 'Blue Hypergiant Core · Rotating Plasma Flames', shortName: 'Blue Star Flames', photo: P.sp11, fx: 'rotate_flames', flameCol: '#38bdf8', motion: 'LIVE Rotating Core + Blue Flames', p: '#38bdf8', s: '#a855f7' },
        { id: 'space_flm_05', name: 'Total Eclipse Corona · Rotating Fire Ring', shortName: 'Eclipse Fire Ring', photo: P.sp15, fx: 'rotate_flames', flameCol: '#fbbf24', motion: 'LIVE Rotating Eclipse + Solar Flares', p: '#fbbf24', s: '#ef4444' },

        // 5x NASA Orbital Missions & Spacewalk
        { id: 'space_orb_01', name: 'NASA Galileo Rotating Earth Flyby · Video', shortName: 'NASA Galileo Flyby', video: NASA_VIDEOS.galileo_earth, photo: P.sp05, fx: 'rotate_video', motion: 'LIVE NASA Flyby Video', p: '#93c5fd', s: '#38bdf8' },
        { id: 'space_orb_02', name: 'NASA SpaceX Crew-13 Orbital Mission · Video', shortName: 'NASA SpaceX Crew', video: NASA_VIDEOS.spacex_crew, photo: P.sp13, fx: 'rotate_video', motion: 'LIVE Official NASA 1080p Video', p: '#e2e8f0', s: '#38bdf8' },
        { id: 'space_orb_03', name: 'Orbital Mars Space Station · 1080p Video', shortName: 'Mars Space Station', video: NASA_VIDEOS.mars_station, photo: P.sp08, fx: 'rotate_video', motion: 'LIVE Orbital Station Video', p: '#fb923c', s: '#38bdf8' },
        { id: 'space_orb_04', name: 'Astronaut Blue Horizon Spacewalk · Twinkle', shortName: 'Astronaut Spacewalk', photo: P.sp02, fx: 'twinkle_stars', motion: 'Orbital Spacewalk + Twinkle', p: '#60a5fa', s: '#e2e8f0' },
        { id: 'space_orb_05', name: 'Saturn Rings Cosmic Orbit · Rotating', shortName: 'Saturn Cosmic Orbit', photo: P.sp08, fx: 'rotate_photo', motion: 'Slow Orbital Ring Rotation', p: '#fbbf24', s: '#93c5fd' },
    ];
    SPACE_SPECS.forEach((sp, idx) => {
        CATALOG.push({
            id: sp.id,
            name: sp.name,
            shortName: sp.shortName,
            category: 'space',
            audience: 'space',
            timeOfDay: 'night',
            engine: sp.video ? 'nasa_video' : 'space_live',
            fx: sp.fx,
            flameCol: sp.flameCol || '#f97316',
            video: sp.video || '',
            motion: sp.motion,
            p: sp.p, s: sp.s, bg: '#02040a', g: 'rgba(56,189,248,0.26)',
            photo: sp.photo, thumb: thumbUrl(sp.photo),
            filter: 'contrast(1.08) saturate(1.18)',
            seed: 100 + idx * 13,
        });
    });

    // =========================================================================
    // 2. PURE DARK-NIGHT MODIFIED CARS (15 Dark Road-Drift + 15s Headlight Blink
    //    + 5 Dark Parked Stance Cars with 15s Headlight Blink — ZERO bright cars!)
    // =========================================================================
    const ROAD_DRIFT_CARS = [
        { id: 'modcar_01', name: 'BMW M4 Blackout DRL · Pitch-Dark Night Drift', shortName: 'BMW M4 Dark DRL', photo: P.mc01, engine: 'bmw_laser_drl', part: 'headlight_strobe', hlCol: '#facc15', p: '#facc15', s: '#38bdf8', flt: 'contrast(1.22) saturate(1.24) brightness(0.92)' },
        { id: 'modcar_02', name: 'BMW M4 Night Vibes · Black Street Drift', shortName: 'BMW M4 Night Street', photo: P.mc02, engine: 'bmw_laser_drl', part: 'wiper_rain', hlCol: '#38bdf8', p: '#38bdf8', s: '#f43f5e', flt: 'contrast(1.2) saturate(1.22) brightness(0.86)' },
        { id: 'modcar_03', name: 'BMW M4 CSL Widebody · Dark Obsidian Drift', shortName: 'BMW M4 CSL Dark', photo: P.mc03, engine: 'bmw_laser_drl', hlCol: '#facc15', p: '#facc15', s: '#f43f5e', flt: 'contrast(1.22) saturate(1.2) brightness(0.82)' },
        { id: 'modcar_04', name: 'Stealth Black Supercar · Midnight Rain Drift', shortName: 'Stealth Rain Drift', photo: P.mc04, engine: 'modcar_reel', part: 'wiper_rain', hlCol: '#22d3ee', p: '#22d3ee', s: '#a855f7', flt: 'contrast(1.22) saturate(1.22) brightness(0.9)' },
        { id: 'modcar_05', name: 'Midnight Night Glow-Up · Dark Neon Reflections', shortName: 'Night Glow-Up Drift', photo: P.mc05, engine: 'modcar_reel', hlCol: '#f43f5e', p: '#f43f5e', s: '#38bdf8', flt: 'contrast(1.24) saturate(1.28) brightness(0.92)' },
        { id: 'modcar_06', name: 'Ferrari SF90 XX Novitec · Dark Night Rosso Drift', shortName: 'Ferrari SF90 Dark', photo: P.mc16, engine: 'modcar_reel', hlCol: '#fde047', p: '#ef4444', s: '#facc15', flt: 'contrast(1.22) saturate(1.24) brightness(0.78)' },
        { id: 'modcar_07', name: 'Pagani Zonda R Exposed Carbon · Midnight Drift', shortName: 'Pagani Carbon Dark', photo: P.mc15, engine: 'modcar_reel', hlCol: '#e0f2fe', p: '#38bdf8', s: '#e2e8f0', flt: 'contrast(1.24) saturate(1.16) brightness(0.76)' },
        { id: 'modcar_08', name: 'Bugatti Chiron Pur Sport Carbon · Obsidian Drift', shortName: 'Bugatti Carbon Dark', photo: P.mc12, engine: 'modcar_reel', hlCol: '#60a5fa', p: '#60a5fa', s: '#f43f5e', flt: 'contrast(1.24) saturate(1.18) brightness(0.78)' },
        { id: 'modcar_09', name: 'Lamborghini Aventador SVJ · Pitch Dark Drift', shortName: 'Aventador SVJ Dark', photo: P.mc17, engine: 'modcar_reel', hlCol: '#fb923c', p: '#f97316', s: '#a855f7', flt: 'contrast(1.22) saturate(1.2) brightness(0.76)' },
        { id: 'modcar_10', name: 'Black Tarmac Night Beast · 360° Highway Drift', shortName: 'Black Tarmac Beast', photo: P.mc06, engine: 'aero_windtunnel', hlCol: '#38bdf8', p: '#38bdf8', s: '#ec4899', flt: 'contrast(1.22) saturate(1.22) brightness(0.88)' },
        { id: 'modcar_11', name: 'Midnight Tunnel Headlights · Dark Speed Drift', shortName: 'Dark Tunnel Beast', photo: P.mc07, engine: 'modcar_reel', hlCol: '#f8fafc', p: '#93c5fd', s: '#f43f5e', flt: 'contrast(1.22) saturate(1.2) brightness(0.86)' },
        { id: 'modcar_12', name: 'Matte Black GT Stealth · Crimson Demon Eyes', shortName: 'Matte Black Stealth', photo: P.mc08, engine: 'bmw_laser_drl', hlCol: '#f43f5e', p: '#ef4444', s: '#facc15', flt: 'contrast(1.24) saturate(1.2) brightness(0.84)' },
        { id: 'modcar_13', name: 'BMW M8 G-Power Noir · Dark Alley Drift', shortName: 'BMW M8 Dark Noir', photo: P.mc18, engine: 'aero_windtunnel', hlCol: '#facc15', p: '#facc15', s: '#38bdf8', flt: 'contrast(1.24) saturate(1.18) brightness(0.74)' },
        { id: 'modcar_14', name: 'Noir Hypercar Silhouette · Midnight 360° Drift', shortName: 'Noir Hypercar Dark', photo: P.mc11, engine: 'modcar_reel', hlCol: '#a855f7', p: '#a855f7', s: '#22d3ee', flt: 'contrast(1.24) saturate(1.2) brightness(0.78)' },
        { id: 'modcar_15', name: 'Stealth Black Widebody · Wet Night Road Drift', shortName: 'Black Widebody Drift', photo: P.mc10, engine: 'modcar_reel', part: 'wiper_rain', hlCol: '#22d3ee', p: '#22d3ee', s: '#f43f5e', flt: 'contrast(1.22) saturate(1.18) brightness(0.8)' },
    ];
    ROAD_DRIFT_CARS.forEach((mc, idx) => {
        CATALOG.push({
            id: mc.id,
            name: mc.name,
            shortName: mc.shortName,
            category: 'cars',
            audience: 'cars',
            timeOfDay: 'night',
            engine: mc.engine || 'modcar_reel',
            part: mc.part || 'headlight_strobe',
            fx: 'car_road_drift',
            hlCol: mc.hlCol || '#facc15',
            motion: 'Dark Road · Msg Drift (L/R/360°) · 15s Blink',
            p: mc.p, s: mc.s, bg: '#030407', g: 'rgba(244,63,94,0.22)',
            photo: mc.photo, thumb: thumbUrl(mc.photo),
            filter: mc.flt || 'contrast(1.22) saturate(1.2) brightness(0.82)',
            seed: 300 + idx * 17,
        });
    });

    // 5 Dark Night Parked Stance Cars ("isko sirf khda rehne de bass" — Stationary + 15s Headlight Blink!)
    const PARKED_CARS = [
        { id: 'car_parked_01', name: 'BMW M4 Pitch-Dark DRL · Parked + 15s Blink', shortName: 'BMW M4 Dark (Parked)', photo: P.mc01, hlCol: '#facc15', p: '#facc15', s: '#38bdf8', flt: 'contrast(1.24) saturate(1.22) brightness(0.92)' },
        { id: 'car_parked_02', name: 'Stealth Black Supercar · Parked Rain + 15s Blink', shortName: 'Stealth Rain (Parked)', photo: P.mc04, hlCol: '#38bdf8', p: '#38bdf8', s: '#a855f7', flt: 'contrast(1.24) saturate(1.2) brightness(0.88)' },
        { id: 'car_parked_03', name: 'Dark Gloss Night Coupe · Parked + 15s Blink', shortName: 'Dark Gloss (Parked)', photo: P.mc05, hlCol: '#f43f5e', p: '#f43f5e', s: '#38bdf8', flt: 'contrast(1.24) saturate(1.25) brightness(0.9)' },
        { id: 'car_parked_04', name: 'Matte Black Exotic · Parked Alley + 15s Blink', shortName: 'Matte Black (Parked)', photo: P.mc09, hlCol: '#22d3ee', p: '#22d3ee', s: '#facc15', flt: 'contrast(1.24) saturate(1.15) brightness(0.78)' },
        { id: 'car_parked_05', name: 'Noir Huracan Stealth · Parked Shadows + 15s Blink', shortName: 'Noir Huracan (Parked)', photo: P.mc14, hlCol: '#f43f5e', p: '#f43f5e', s: '#a855f7', flt: 'contrast(1.24) saturate(1.18) brightness(0.76)' },
    ];
    PARKED_CARS.forEach((pk, idx) => {
        CATALOG.push({
            id: pk.id,
            name: pk.name,
            shortName: pk.shortName,
            category: 'cars',
            audience: 'cars',
            timeOfDay: 'night',
            engine: 'modcar_reel',
            fx: 'car_parked_blink',
            hlCol: pk.hlCol,
            motion: 'Dark Parked Stance · 15s Headlight Blink',
            p: pk.p, s: pk.s, bg: '#030407', g: 'rgba(122,162,255,0.18)',
            photo: pk.photo, thumb: thumbUrl(pk.photo),
            filter: pk.flt || 'contrast(1.24) saturate(1.18) brightness(0.82)',
            seed: 420 + idx * 19,
        });
    });

    // =========================================================================
    // 3. AMBIENT LED CAR INTERIORS (10 Luxury Illuminated Cabin Views)
    // =========================================================================
    const INTERIOR_SPECS = [
        { id: 'interior_01', name: 'RGB Ambient Dashboard · Cyan-Purple Glow', shortName: 'RGB Cyan Cockpit', photo: P.in01, led1: '#22d3ee', led2: '#a855f7' },
        { id: 'interior_02', name: 'AMG Night Ambient Cabin · Neon Violet Strip', shortName: 'AMG Violet Cabin', photo: P.in07, led1: '#a855f7', led2: '#ec4899' },
        { id: 'interior_03', name: 'Supercar Crimson Cockpit · Red LED Dash', shortName: 'Crimson Red Cabin', photo: P.in03, led1: '#f43f5e', led2: '#fb923c' },
        { id: 'interior_04', name: 'Midnight Highway Steering · Ice Blue Ambient', shortName: 'Midnight Blue Dash', photo: P.in04, led1: '#38bdf8', led2: '#818cf8' },
        { id: 'interior_05', name: 'Porsche GT3 Alcantara · Emerald Console LED', shortName: 'GT3 Emerald Cabin', photo: P.in02, led1: '#34d399', led2: '#22d3ee' },
        { id: 'interior_06', name: 'Ferrari Rosso Interior · Gold Gauge Ambient', shortName: 'Ferrari Gold Dash', photo: P.in06, led1: '#ef4444', led2: '#facc15' },
        { id: 'interior_07', name: 'Luxury Coupe Night Rain · Sapphire LED Trim', shortName: 'Sapphire Rain Cabin', photo: P.in09, led1: '#60a5fa', led2: '#38bdf8' },
        { id: 'interior_08', name: 'Sport Chrono Console · Amber Ambient Glow', shortName: 'Chrono Amber Dash', photo: P.in08, led1: '#f59e0b', led2: '#f43f5e' },
        { id: 'interior_09', name: 'Hypercar Carbon Monocoque · Cyber Pink LED', shortName: 'Hypercar Pink Cabin', photo: P.in10, led1: '#ec4899', led2: '#38bdf8' },
        { id: 'interior_10', name: 'Classic GT Driver Seat · Warm Sunset Ambient', shortName: 'GT Sunset Interior', photo: P.in05, led1: '#fb923c', led2: '#facc15' },
    ];
    INTERIOR_SPECS.forEach((it, idx) => {
        CATALOG.push({
            id: it.id,
            name: it.name,
            shortName: it.shortName,
            category: 'interiors',
            audience: 'interiors',
            timeOfDay: 'night',
            engine: 'interior_ambient',
            fx: 'ambient_interior',
            led1: it.led1,
            led2: it.led2,
            motion: 'Pulsing RGB Dashboard LED Glow',
            p: it.led1, s: it.led2, bg: '#05060a', g: 'rgba(168,85,247,0.22)',
            photo: it.photo, thumb: thumbUrl(it.photo),
            filter: 'contrast(1.1) saturate(1.18)',
            seed: 550 + idx * 17,
        });
    });

    // =========================================================================
    // 4. HOODED BINARY MATRIX HACKERS (10 Worlds — Founder's Exact 2 Images + 8!)
    // =========================================================================
    const HACKER_SPECS = [
        { id: 'hacker_01', name: 'Hooded Cyan Binary Hacker · Live 0101 Rain', shortName: 'Cyan Binary Hacker', photo: P.hkBlue, matCol: '#38bdf8', flt: 'contrast(1.08) saturate(1.14)', eng: 'kernel_rain' },
        { id: 'hacker_02', name: 'Hooded Green Matrix Hacker · Live 0101 Rain', shortName: 'Green Matrix Hacker', photo: P.hkGreen, matCol: '#10b981', flt: 'contrast(1.1) saturate(1.2)', eng: 'kernel_rain' },
        { id: 'hacker_03', name: 'Red-Team Crimson Hooded Hacker · 0101 Rain', shortName: 'Crimson Hood Hacker', photo: P.hkBlue, matCol: '#ef4444', flt: 'contrast(1.14) saturate(1.35) hue-rotate(145deg)', eng: 'kernel_rain' },
        { id: 'hacker_04', name: 'Ultraviolet Shadow Hacker · Live 0101 Rain', shortName: 'Violet Hood Hacker', photo: P.hkGreen, matCol: '#a855f7', flt: 'contrast(1.14) saturate(1.3) hue-rotate(155deg)', eng: 'kernel_rain' },
        { id: 'hacker_05', name: 'Gold Sovereign Cipher Hacker · Live 0101', shortName: 'Gold Cipher Hacker', photo: P.hkBlue, matCol: '#facc15', flt: 'contrast(1.12) saturate(1.3) hue-rotate(-145deg)', eng: 'kernel_rain' },
        { id: 'hacker_06', name: 'Ghost Monochrome Hacker · Ice 0101 Matrix', shortName: 'Ghost Mono Hacker', photo: P.hkGreen, matCol: '#e2e8f0', flt: 'contrast(1.18) saturate(0.15)', eng: 'kernel_rain' },
        { id: 'hacker_07', name: 'Emerald Kernel Code Stream · Live Matrix', shortName: 'Emerald Matrix Code', photo: P.hk01, matCol: '#10b981', flt: 'contrast(1.12) saturate(1.25)', eng: 'kernel_rain' },
        { id: 'hacker_08', name: 'Orbital Cyber Threat Globe · Live Binary', shortName: 'Cyber Threat Globe', photo: P.sp01, matCol: '#34d399', flt: 'contrast(1.14) saturate(1.22) hue-rotate(-40deg)', eng: 'threat_globe' },
        { id: 'hacker_09', name: 'Cold-Aisle Server Breach · Live Hex Rain', shortName: 'Server Ops Matrix', photo: P.hk02, matCol: '#22d3ee', flt: 'contrast(1.12) saturate(1.18)', eng: 'kernel_rain' },
        { id: 'hacker_10', name: 'Macro Silicon Zero-Day · Live Cyber Rain', shortName: 'Silicon Zero-Day', photo: P.hk03, matCol: '#38bdf8', flt: 'contrast(1.12) saturate(1.2)', eng: 'kernel_rain' },
    ];
    HACKER_SPECS.forEach((hk, idx) => {
        CATALOG.push({
            id: hk.id,
            name: hk.name,
            shortName: hk.shortName,
            category: 'hacker',
            audience: 'hacker',
            timeOfDay: 'night',
            engine: hk.eng,
            fx: 'hacker_binary',
            matCol: hk.matCol,
            motion: 'LIVE Falling 0101 Binary Rain',
            p: hk.matCol, s: '#e2e8f0', bg: '#020709', g: 'rgba(16,185,129,0.22)',
            photo: hk.photo, thumb: thumbUrl(hk.photo),
            filter: hk.flt,
            seed: 700 + idx * 17,
        });
    });

    // =========================================================================
    // 5. FALLING WATERFALLS & LIVING NATURE WONDERS (10 Worlds — First 5 = Falling Water!)
    // =========================================================================
    const ENV_SPECS = [
        // 5x LIVE FALLING WATERFALLS ("1st me pani girna chahiye ... pani haina wo girna chahiye")
        { id: 'env_01', name: 'Giant Cliff Waterfall · Live Falling Water', shortName: 'Giant Falling Falls', photo: P.wf01, fx: 'waterfall_live', eng: 'env_waterfall', motion: 'LIVE 60fps Falling Water + Mist', p: '#38bdf8', s: '#a7f3d0' },
        { id: 'env_02', name: 'Emerald Jungle Cascade · Live Falling Water', shortName: 'Jungle Waterfall', photo: P.wf02, fx: 'waterfall_live', eng: 'env_waterfall', motion: 'LIVE Falling Rainforest Water', p: '#34d399', s: '#38bdf8' },
        { id: 'env_03', name: 'Misty Canyon Twin Falls · Live Falling Water', shortName: 'Canyon Twin Falls', photo: P.wf03, fx: 'waterfall_live', eng: 'env_waterfall', motion: 'LIVE Cascading Canyon Water', p: '#60a5fa', s: '#e0f2fe' },
        { id: 'env_04', name: 'Alpine Valley Waterfall · Live Falling Water', shortName: 'Alpine Waterfall', photo: P.wf04, fx: 'waterfall_live', eng: 'env_waterfall', motion: 'LIVE Alpine Water Cascade', p: '#7dd3fc', s: '#34d399' },
        { id: 'env_05', name: 'Midnight Crystal Falls · Live Falling Water', shortName: 'Midnight Glow Falls', photo: P.wf05, fx: 'waterfall_live', eng: 'env_waterfall', motion: 'LIVE Bioluminescent Water Fall', p: '#22d3ee', s: '#a78bfa' },

        // 5x Living Scenic Natural Wonders (Rainstorm, Aurora, Forest Rain, Lake, Valley)
        { id: 'env_06', name: 'Supercell Stormfront · Live Falling Rain', shortName: 'Storm Falling Rain', photo: P.nt01, fx: 'rain_nature', eng: 'env_rain_storm', motion: 'LIVE Falling Storm Rain + Flash', p: '#38bdf8', s: '#a855f7' },
        { id: 'env_07', name: 'Aurora Borealis Glacial Peaks · Flowing', shortName: 'Aurora Borealis', photo: P.nt02, fx: 'aurora_live', eng: 'env_aurora_peaks', motion: 'LIVE Flowing Northern Lights', p: '#34d399', s: '#38bdf8' },
        { id: 'env_08', name: 'Emerald Misty Pine Forest · Gentle Rain', shortName: 'Forest Soft Rain', photo: P.nt03, fx: 'rain_nature', eng: 'env_rain_storm', motion: 'LIVE Forest Raindrops', p: '#10b981', s: '#6ee7b7' },
        { id: 'env_09', name: 'Mountain Mirror Lake · Dawn Breeze', shortName: 'Mountain Mirror Lake', photo: P.nt04, fx: 'aurora_live', eng: 'env_aurora_peaks', motion: 'Gentle Water & Mist Drift', p: '#93c5fd', s: '#fde68a' },
        { id: 'env_10', name: 'Emerald Valley Wonder · Cloud Glide', shortName: 'Emerald Valley', photo: P.nt05, fx: 'aurora_live', eng: 'env_aurora_peaks', motion: 'Atmospheric Mist & Depth Glide', p: '#34d399', s: '#93c5fd' },
    ];
    ENV_SPECS.forEach((ev, idx) => {
        CATALOG.push({
            id: ev.id,
            name: ev.name,
            shortName: ev.shortName,
            category: 'environment',
            audience: 'nature',
            timeOfDay: idx >= 4 && idx <= 6 ? 'night' : 'day',
            engine: ev.eng,
            fx: ev.fx,
            motion: ev.motion,
            p: ev.p, s: ev.s, bg: '#04090c', g: 'rgba(56,189,248,0.22)',
            photo: ev.photo, thumb: thumbUrl(ev.photo),
            filter: idx === 4 ? 'contrast(1.12) saturate(1.22) brightness(0.84)' : 'contrast(1.06) saturate(1.16)',
            seed: 900 + idx * 23,
        });
    });

    // =========================================================================
    // 60FPS INTERACTIVE FX OVERLAY & SCENE RENDERER
    // =========================================================================
    const FxRenderer = {
        _stars: null,
        _drops: null,
        _water: null,
        _flames: null,
        _smoke: [],
        _init() {
            if (!this._stars) {
                this._stars = Array.from({ length: 150 }, (_, i) => ({
                    x: ((i * 73.13 + 11) % 100) / 100,
                    y: ((i * 41.79 + 7) % 100) / 100,
                    ph: i * 1.37,
                    sp: 1.4 + (i % 5) * 0.65,
                    sz: 1.0 + (i % 4) * 0.9,
                }));
            }
            if (!this._drops) {
                this._drops = Array.from({ length: 68 }, (_, i) => ({
                    x: (i + 0.3) / 68,
                    y: ((i * 37) % 100) / 100,
                    sp: 0.55 + ((i * 19) % 100) / 110,
                }));
            }
            if (!this._water) {
                this._water = Array.from({ length: 110 }, (_, i) => ({
                    x: 0.14 + ((i * 29.7) % 72) / 100,
                    y: ((i * 47.3) % 100) / 100,
                    len: 22 + (i % 5) * 14,
                    sp: 1.2 + (i % 6) * 0.32,
                    w: 1.2 + (i % 3) * 1.1,
                }));
            }
            if (!this._flames) {
                this._flames = Array.from({ length: 64 }, (_, i) => ({
                    ang: (i / 64) * Math.PI * 2,
                    ph: i * 0.91,
                    sp: 1.5 + (i % 5) * 0.45,
                    len: 0.24 + (i % 4) * 0.12,
                }));
            }
        },

        spawnDriftSmoke(cx, cy, count, col) {
            for (let i = 0; i < count; i++) {
                this._smoke.push({
                    x: cx + (Math.random() - 0.5) * 140,
                    y: cy + (Math.random() - 0.5) * 55,
                    vx: (Math.random() - 0.5) * 150,
                    vy: -25 - Math.random() * 85,
                    r: 18 + Math.random() * 34,
                    life: 1.0,
                    col: col || 'rgba(226,232,240,0.45)',
                });
            }
            if (this._smoke.length > 95) this._smoke.splice(0, this._smoke.length - 95);
        },

        draw(spec, ctx, w, h, t, dt, scrollVal, impulse, driftState) {
            this._init();
            ctx.clearRect(0, 0, w, h);
            const fx = spec.fx || 'none';

            if (fx === 'earth_3d_rotate') {
                this._drawEarth3D(ctx, w, h, t, scrollVal, impulse);
            } else if (fx === 'twinkle_stars') {
                this._drawTwinkleStars(ctx, w, h, t, spec.p);
            } else if (fx === 'rotate_flames') {
                this._drawRotatingFlames(ctx, w, h, t, scrollVal, spec.flameCol || '#f97316', spec.s || '#fde047');
            } else if (fx === 'car_road_drift') {
                this._drawCarRoadDrift(ctx, w, h, t, dt, scrollVal, impulse, spec, driftState);
            } else if (fx === 'car_parked_blink') {
                this._drawHeadlightBlink15s(ctx, w, h, t, spec.hlCol || '#f8fafc', false);
            } else if (fx === 'ambient_interior') {
                this._drawAmbientInteriorLED(ctx, w, h, t, spec.led1 || '#22d3ee', spec.led2 || '#a855f7');
            } else if (fx === 'hacker_binary') {
                this._drawHackerBinaryRain(ctx, w, h, t, scrollVal, impulse, spec.matCol || '#10b981');
            } else if (fx === 'waterfall_live') {
                this._drawWaterfallCascade(ctx, w, h, t, spec.p || '#38bdf8');
            } else if (fx === 'rain_nature') {
                this._drawNatureRain(ctx, w, h, t, spec.p || '#38bdf8');
            } else if (fx === 'aurora_live') {
                this._drawAuroraWaves(ctx, w, h, t, spec.p || '#34d399', spec.s || '#38bdf8');
            }
        },

        _drawTwinkleStars(ctx, w, h, t, accent) {
            for (const s of this._stars) {
                const tw = Math.pow(0.5 + 0.5 * Math.sin(t * s.sp + s.ph), 2.4);
                if (tw < 0.08) continue;
                const sx = s.x * w;
                const sy = s.y * h;
                const r = s.sz * (0.7 + tw * 1.4);
                ctx.save();
                ctx.globalAlpha = Math.min(0.95, tw);
                ctx.fillStyle = '#ffffff';
                ctx.beginPath();
                ctx.arc(sx, sy, r * 0.55, 0, Math.PI * 2);
                ctx.fill();
                // 4-point Hubble diffraction sparkle spikes on bright stars
                if (tw > 0.62 && s.sz > 1.8) {
                    const arm = r * 4.2;
                    ctx.strokeStyle = accent || '#e0f2fe';
                    ctx.lineWidth = 1.0;
                    ctx.beginPath();
                    ctx.moveTo(sx - arm, sy); ctx.lineTo(sx + arm, sy);
                    ctx.moveTo(sx, sy - arm); ctx.lineTo(sx, sy + arm);
                    ctx.stroke();
                }
                ctx.restore();
            }
        },

        _drawEarth3D(ctx, w, h, t, scrollVal, impulse) {
            this._drawTwinkleStars(ctx, w, h, t, '#93c5fd');
            const spin = t * 0.22 + scrollVal * 0.45;
            const cx = w * 0.52;
            const cy = h * 0.52;
            const R = Math.min(w, h) * (0.33 + impulse * 0.01);

            const atmo = ctx.createRadialGradient(cx, cy, R * 0.78, cx, cy, R * 1.38);
            atmo.addColorStop(0, 'rgba(56,189,248,0.38)');
            atmo.addColorStop(0.55, 'rgba(37,99,235,0.16)');
            atmo.addColorStop(1, 'rgba(2,5,12,0)');
            ctx.fillStyle = atmo;
            ctx.beginPath(); ctx.arc(cx, cy, R * 1.38, 0, Math.PI * 2); ctx.fill();

            ctx.save();
            ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.clip();
            const ocean = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.3, R * 0.1, cx, cy, R * 1.08);
            ocean.addColorStop(0, '#1e5aa8');
            ocean.addColorStop(0.55, '#0b2248');
            ocean.addColorStop(1, '#020612');
            ctx.fillStyle = ocean;
            ctx.fillRect(cx - R, cy - R, R * 2, R * 2);

            const blobs = [
                { lon: 0.3, lat: -0.2, rx: 0.42, ry: 0.28 },
                { lon: 1.7, lat: 0.14, rx: 0.36, ry: 0.34 },
                { lon: 3.1, lat: -0.08, rx: 0.48, ry: 0.26 },
                { lon: 4.5, lat: 0.22, rx: 0.34, ry: 0.24 },
            ];
            for (const b of blobs) {
                const ang = (b.lon + spin) % (Math.PI * 2);
                const vis = Math.cos(ang);
                if (vis < -0.2) continue;
                const bx = cx + Math.sin(ang) * R * 0.85;
                const by = cy + b.lat * R;
                const sx = Math.max(0.18, Math.abs(vis));
                ctx.fillStyle = 'rgba(34,197,94,0.34)';
                ctx.save(); ctx.translate(bx, by); ctx.scale(sx, 1);
                ctx.beginPath(); ctx.ellipse(0, 0, R * b.rx, R * b.ry, 0.2, 0, Math.PI * 2); ctx.fill();
                ctx.restore();
                if (Math.sin(ang) > 0.05) {
                    ctx.fillStyle = 'rgba(250,204,21,0.78)';
                    for (let k = 0; k < 7; k++) {
                        ctx.fillRect(bx + Math.sin(k * 8 + b.lon) * R * 0.14 * sx, by + Math.cos(k * 6 + b.lat) * R * 0.12, 2.4, 2.4);
                    }
                }
            }
            const sh = ctx.createRadialGradient(cx - R * 0.42, cy - R * 0.3, R * 0.35, cx + R * 0.25, cy + R * 0.15, R * 1.25);
            sh.addColorStop(0, 'rgba(255,255,255,0.06)');
            sh.addColorStop(0.6, 'rgba(2,6,18,0.2)');
            sh.addColorStop(1, 'rgba(1,3,10,0.9)');
            ctx.fillStyle = sh;
            ctx.fillRect(cx - R, cy - R, R * 2, R * 2);
            ctx.restore();

            ctx.strokeStyle = 'rgba(125,211,252,0.5)';
            ctx.lineWidth = 2;
            ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
        },

        _drawRotatingFlames(ctx, w, h, t, scrollVal, c1, c2) {
            this._drawTwinkleStars(ctx, w, h, t, c2);
            const cx = w * 0.5;
            const cy = h * 0.5;
            const R = Math.min(w, h) * 0.22;
            const rot = t * 0.55 + scrollVal * 0.35;

            // Erupting animated solar flame tongues around the rotating core
            ctx.save();
            ctx.globalCompositeOperation = 'screen';
            for (const f of this._flames) {
                const a = f.ang + rot * 0.7;
                const pulse = 0.55 + 0.45 * Math.sin(t * f.sp * 2.4 + f.ph);
                const flameLen = R * (0.38 + f.len * pulse * 1.7);
                const x0 = cx + Math.cos(a) * R * 0.94;
                const y0 = cy + Math.sin(a) * R * 0.94;
                const x1 = cx + Math.cos(a + 0.12 * Math.sin(t * 3 + f.ph)) * (R + flameLen);
                const y1 = cy + Math.sin(a + 0.12 * Math.sin(t * 3 + f.ph)) * (R + flameLen);
                const g = ctx.createLinearGradient(x0, y0, x1, y1);
                g.addColorStop(0, c2);
                g.addColorStop(0.45, c1);
                g.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.strokeStyle = g;
                ctx.lineWidth = 5 + pulse * 11;
                ctx.lineCap = 'round';
                ctx.beginPath();
                ctx.moveTo(x0, y0);
                ctx.quadraticCurveTo(
                    cx + Math.cos(a - 0.14) * (R + flameLen * 0.55),
                    cy + Math.sin(a - 0.14) * (R + flameLen * 0.55),
                    x1, y1
                );
                ctx.stroke();
            }

            // Glowing outer corona
            const cor = ctx.createRadialGradient(cx, cy, R * 0.75, cx, cy, R * 2.1);
            cor.addColorStop(0, c2);
            cor.addColorStop(0.35, c1);
            cor.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.globalAlpha = 0.42;
            ctx.fillStyle = cor;
            ctx.beginPath(); ctx.arc(cx, cy, R * 2.1, 0, Math.PI * 2); ctx.fill();
            ctx.restore();

            // Rotating glowing sphere core with plasma bands
            ctx.save();
            ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.clip();
            const coreG = ctx.createRadialGradient(cx - R * 0.28, cy - R * 0.25, R * 0.1, cx, cy, R * 1.05);
            coreG.addColorStop(0, '#fffbeb');
            coreG.addColorStop(0.45, c2);
            coreG.addColorStop(0.85, c1);
            coreG.addColorStop(1, '#1a0602');
            ctx.fillStyle = coreG;
            ctx.fillRect(cx - R, cy - R, R * 2, R * 2);
            ctx.strokeStyle = 'rgba(255,255,255,0.22)';
            ctx.lineWidth = 6;
            for (let b = -3; b <= 3; b++) {
                ctx.beginPath();
                const off = ((rot * 45 + b * 36) % (R * 2)) - R;
                ctx.ellipse(cx + off * 0.35, cy + b * R * 0.26, R * 0.85, R * 0.16, 0.18, 0, Math.PI * 2);
                ctx.stroke();
            }
            ctx.restore();
        },

        _drawHeadlightBlink15s(ctx, w, h, t, hlCol, forceFlash) {
            // Moody nocturnal vignette so every dark car pops with cinematic night contrast
            const vig = ctx.createRadialGradient(w * 0.5, h * 0.52, Math.min(w, h) * 0.24, w * 0.5, h * 0.52, Math.max(w, h) * 0.78);
            vig.addColorStop(0, 'rgba(0,0,0,0)');
            vig.addColorStop(1, 'rgba(2,3,7,0.58)');
            ctx.fillStyle = vig;
            ctx.fillRect(0, 0, w, h);

            // Exact 15-second double-blink cycle (sharp laser flash twice at 0.00-0.24s & 0.36-0.64s every 15s!)
            const cyc = t % 15.0;
            const blink1 = (cyc >= 0.0 && cyc < 0.24) ? Math.sin((cyc / 0.24) * Math.PI) : 0;
            const blink2 = (cyc >= 0.36 && cyc < 0.64) ? Math.sin(((cyc - 0.36) / 0.28) * Math.PI) : 0;
            const intensity = Math.max(blink1, blink2, forceFlash ? 0.96 : 0);

            const ly = h * 0.56;
            const lx1 = w * 0.35;
            const lx2 = w * 0.65;

            ctx.save();
            ctx.globalCompositeOperation = 'screen';

            // Subtle constant dark-night angel-eye DRL ember glow even between 15s blinks
            [lx1, lx2].forEach(lx => {
                const drl = ctx.createRadialGradient(lx, ly, 2, lx, ly, Math.min(w, h) * 0.1);
                drl.addColorStop(0, hlCol);
                drl.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.globalAlpha = 0.22 + intensity * 0.68;
                ctx.fillStyle = drl;
                ctx.beginPath(); ctx.arc(lx, ly, Math.min(w, h) * 0.1, 0, Math.PI * 2); ctx.fill();
            });

            if (intensity <= 0.02) { ctx.restore(); return; }

            [lx1, lx2].forEach(lx => {
                // Bright radial LED headlight high-beam bloom
                const g = ctx.createRadialGradient(lx, ly, 4, lx, ly, Math.min(w, h) * 0.4);
                g.addColorStop(0, `rgba(255, 255, 255, ${(0.98 * intensity).toFixed(2)})`);
                g.addColorStop(0.24, hlCol);
                g.addColorStop(1, 'rgba(0, 0, 0, 0)');
                ctx.globalAlpha = Math.min(1, intensity * 0.96);
                ctx.fillStyle = g;
                ctx.beginPath(); ctx.arc(lx, ly, Math.min(w, h) * 0.4, 0, Math.PI * 2); ctx.fill();

                // Forward laser beam cone onto dark wet tarmac
                ctx.globalAlpha = intensity * 0.46;
                const beam = ctx.createLinearGradient(lx, ly, lx, h);
                beam.addColorStop(0, '#ffffff');
                beam.addColorStop(0.35, hlCol);
                beam.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.fillStyle = beam;
                ctx.beginPath();
                ctx.moveTo(lx - 18, ly);
                ctx.lineTo(lx + 18, ly);
                ctx.lineTo(lx + w * 0.18, h);
                ctx.lineTo(lx - w * 0.18, h);
                ctx.closePath();
                ctx.fill();
            });

            // Soft wet-asphalt reflection pools below each headlight during blink
            [lx1, lx2].forEach(lx => {
                const refG = ctx.createRadialGradient(lx, h * 0.86, 4, lx, h * 0.86, w * 0.16);
                refG.addColorStop(0, hlCol);
                refG.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.globalAlpha = intensity * 0.28;
                ctx.fillStyle = refG;
                ctx.beginPath();
                ctx.ellipse(lx, h * 0.87, w * 0.14, h * 0.045, 0, 0, Math.PI * 2);
                ctx.fill();
            });

            // Horizontal cinema anamorphic laser headlight flare streak
            const streak = ctx.createLinearGradient(w * 0.05, ly, w * 0.95, ly);
            streak.addColorStop(0, 'rgba(0,0,0,0)');
            streak.addColorStop(0.32, hlCol);
            streak.addColorStop(0.5, '#ffffff');
            streak.addColorStop(0.68, hlCol);
            streak.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.globalAlpha = intensity * 0.86;
            ctx.fillStyle = streak;
            ctx.fillRect(w * 0.05, ly - 4, w * 0.9, 8);
            ctx.restore();
        },

        _drawCarRoadDrift(ctx, w, h, t, dt, scrollVal, impulse, spec, drift) {
            const c1 = spec.p || '#38bdf8';
            const c2 = spec.s || '#f43f5e';
            const horizon = h * 0.56;
            const speed = 1.0 + (drift.active ? 1.8 : 0) + impulse * 0.8;

            // Moving wet neon road lane dashes & glowing side curbs rushing forward
            ctx.save();
            ctx.globalCompositeOperation = 'screen';
            for (let i = 0; i < 12; i++) {
                const ph = ((i / 12) + t * 0.65 * speed + scrollVal * 0.04) % 1;
                const z = Math.pow(ph, 2.2);
                const y1 = horizon + z * (h - horizon);
                const y2 = horizon + Math.min(1, z * 1.15) * (h - horizon);
                const spread = 0.08 + z * 0.48;

                // Left & Right neon road boundary streaks
                ctx.strokeStyle = i % 2 === 0 ? c1 : c2;
                ctx.globalAlpha = Math.min(0.65, z * 0.85);
                ctx.lineWidth = 1.4 + z * 3.8;
                ctx.beginPath();
                ctx.moveTo(w * (0.5 - spread), y1);
                ctx.lineTo(w * (0.5 - spread * 1.12), y2);
                ctx.moveTo(w * (0.5 + spread), y1);
                ctx.lineTo(w * (0.5 + spread * 1.12), y2);
                ctx.stroke();

                // Center highway dashed line rushing past
                ctx.strokeStyle = 'rgba(255,255,255,0.42)';
                ctx.lineWidth = 1.5 + z * 5;
                ctx.beginPath();
                ctx.moveTo(w * 0.5, y1);
                ctx.lineTo(w * 0.5, y2);
                ctx.stroke();
            }

            // Passing speed light-streaks along edges
            ctx.strokeStyle = 'rgba(255,255,255,0.22)';
            ctx.lineWidth = 1.5;
            for (let k = 0; k < 16; k++) {
                const ph = ((k * 0.13 + t * 0.9 * speed) % 1);
                const sx = k % 2 === 0 ? w * (0.04 + ph * 0.12) : w * (0.96 - ph * 0.12);
                const sy = horizon * 0.4 + ph * h * 0.55;
                ctx.beginPath();
                ctx.moveTo(sx, sy);
                ctx.lineTo(sx + (k % 2 === 0 ? -36 : 36) * ph, sy + 24 * ph);
                ctx.stroke();
            }
            ctx.restore();

            // Active Drift Maneuver Tire Smoke + Exhaust Backfire + Sparks!
            if (drift.active) {
                const prog = drift.progress;
                if (prog < 0.85 && Math.random() < 0.72) {
                    const smokeX = w * 0.5 + (drift.mode === 'right' ? 95 : (drift.mode === 'left' ? -95 : Math.cos(prog * Math.PI * 4) * 120));
                    this.spawnDriftSmoke(smokeX, h * 0.74, 3, 'rgba(226, 232, 240, 0.36)');
                }
                // Exhaust backfire pop flame burst!
                if (prog > 0.1 && prog < 0.55 && Math.sin(t * 36) > 0.25) {
                    ctx.save();
                    ctx.globalCompositeOperation = 'screen';
                    const fx = w * 0.5 + (drift.mode === 'right' ? -70 : 70);
                    const fy = h * 0.72;
                    const fg = ctx.createRadialGradient(fx, fy, 4, fx, fy, 75);
                    fg.addColorStop(0, '#ffffff');
                    fg.addColorStop(0.3, '#38bdf8');
                    fg.addColorStop(0.65, '#f97316');
                    fg.addColorStop(1, 'rgba(0,0,0,0)');
                    ctx.fillStyle = fg;
                    ctx.beginPath(); ctx.arc(fx, fy, 75, 0, Math.PI * 2); ctx.fill();
                    ctx.restore();
                }
            }

            // Update & render volumetric drift tire smoke puffs
            for (let i = this._smoke.length - 1; i >= 0; i--) {
                const p = this._smoke[i];
                p.x += p.vx * dt;
                p.y += p.vy * dt;
                p.r += 34 * dt;
                p.life -= dt * 0.72;
                if (p.life <= 0) { this._smoke.splice(i, 1); continue; }
                const sg = ctx.createRadialGradient(p.x, p.y, 4, p.x, p.y, p.r);
                sg.addColorStop(0, `rgba(226, 232, 240, ${(p.life * 0.36).toFixed(2)})`);
                sg.addColorStop(0.6, `rgba(148, 163, 184, ${(p.life * 0.16).toFixed(2)})`);
                sg.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.fillStyle = sg;
                ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
            }

            // Exact 15-Second Headlight Double-Blink (+ flash on drift exit!)
            const exitFlash = drift.active && drift.progress > 0.78 && drift.progress < 0.94;
            this._drawHeadlightBlink15s(ctx, w, h, t, spec.hlCol || '#f8fafc', exitFlash);
        },

        _drawAmbientInteriorLED(ctx, w, h, t, led1, led2) {
            const breathe = 0.55 + 0.45 * Math.sin(t * 1.15);
            ctx.save();
            ctx.globalCompositeOperation = 'screen';
            // Dual synchronized fiber-optic cabin LED strips (upper dash + center console)
            const stripY = h * 0.61;
            const g = ctx.createLinearGradient(0, stripY, w, stripY);
            g.addColorStop(0, led1);
            g.addColorStop(0.5, led2);
            g.addColorStop(1, led1);
            ctx.strokeStyle = g;
            ctx.globalAlpha = 0.52 + breathe * 0.34;
            ctx.lineWidth = 3.2;
            ctx.shadowBlur = 26;
            ctx.shadowColor = led1;
            ctx.beginPath();
            ctx.moveTo(0, stripY + 34);
            ctx.quadraticCurveTo(w * 0.28, stripY - 12, w * 0.5, stripY - 8);
            ctx.quadraticCurveTo(w * 0.72, stripY - 12, w, stripY + 34);
            ctx.stroke();

            // Lower console accent line for editorial cockpit depth
            ctx.globalAlpha = 0.26 + breathe * 0.22;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(w * 0.16, stripY + 72);
            ctx.quadraticCurveTo(w * 0.5, stripY + 46, w * 0.84, stripY + 72);
            ctx.stroke();

            // Soft door-trim & footwell ambient reflection wash
            const wash = ctx.createRadialGradient(w * 0.5, h * 0.72, 20, w * 0.5, h * 0.72, w * 0.55);
            wash.addColorStop(0, led2);
            wash.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.globalAlpha = 0.14 + breathe * 0.1;
            ctx.fillStyle = wash;
            ctx.fillRect(0, h * 0.4, w, h * 0.6);
            ctx.restore();
        },

        _drawHackerBinaryRain(ctx, w, h, t, scrollVal, impulse, col) {
            ctx.save();
            // Subtle luxury edge vignette so chat text remains crisp over binary matrix
            const vig = ctx.createRadialGradient(w * 0.5, h * 0.5, Math.min(w, h) * 0.22, w * 0.5, h * 0.5, Math.max(w, h) * 0.75);
            vig.addColorStop(0, 'rgba(0,0,0,0)');
            vig.addColorStop(1, 'rgba(2,6,12,0.52)');
            ctx.fillStyle = vig;
            ctx.fillRect(0, 0, w, h);

            const speed = 1.0 + impulse * 1.4;
            for (let idx = 0; idx < this._drops.length; idx++) {
                const d = this._drops[idx];
                const isBg = idx % 2 === 0;
                ctx.font = isBg ? '500 10.5px "JetBrains Mono", monospace' : '700 13.5px "JetBrains Mono", monospace';
                const x = d.x * w;
                const y = ((d.y * h + t * (isBg ? 64 : 102) * d.sp * speed + scrollVal * 40) % (h + 150)) - 50;
                const trailLen = isBg ? 5 : 8;
                for (let k = 0; k < trailLen; k++) {
                    const cy = y - k * (isBg ? 13 : 16);
                    if (cy < -16 || cy > h) continue;
                    const baseAlpha = isBg ? 0.34 : 0.84;
                    ctx.globalAlpha = k === 0 ? baseAlpha : Math.max(0.04, (baseAlpha * 0.58) - k * 0.068);
                    ctx.fillStyle = k === 0 ? '#f8fafc' : col;
                    const bit = ((Math.floor(t * 5 + k + d.x * 130)) % 2 === 0) ? '1' : '0';
                    ctx.fillText(bit, x, cy);
                }
            }
            ctx.restore();
        },

        _drawWaterfallCascade(ctx, w, h, t, accent) {
            ctx.save();
            ctx.globalCompositeOperation = 'screen';
            // Continuous 60fps falling water ribbons cascading downward
            for (const s of this._water) {
                const x = s.x * w + Math.sin(t * 1.4 + s.x * 20) * 3;
                const y = ((s.y * h + t * 210 * s.sp) % (h + s.len)) - s.len;
                const g = ctx.createLinearGradient(x, y, x, y + s.len);
                g.addColorStop(0, 'rgba(255,255,255,0)');
                g.addColorStop(0.45, 'rgba(224,242,254,0.46)');
                g.addColorStop(1, 'rgba(255,255,255,0)');
                ctx.strokeStyle = g;
                ctx.lineWidth = s.w;
                ctx.beginPath();
                ctx.moveTo(x, y);
                ctx.lineTo(x, y + s.len);
                ctx.stroke();
            }

            // Rising misty water spray cloud at bottom of waterfall
            for (let m = 0; m < 6; m++) {
                const mx = w * (0.2 + m * 0.12) + Math.sin(t * 0.8 + m) * 28;
                const my = h * 0.88 - ((t * 22 + m * 35) % 60);
                const mr = 95 + (m % 3) * 35;
                const mg = ctx.createRadialGradient(mx, my, 8, mx, my, mr);
                mg.addColorStop(0, 'rgba(224, 242, 254, 0.26)');
                mg.addColorStop(0.5, accent);
                mg.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.globalAlpha = 0.24;
                ctx.fillStyle = mg;
                ctx.beginPath(); ctx.arc(mx, my, mr, 0, Math.PI * 2); ctx.fill();
            }
            ctx.restore();
        },

        _drawNatureRain(ctx, w, h, t, accent) {
            ctx.save();
            ctx.strokeStyle = 'rgba(224, 242, 254, 0.34)';
            ctx.lineWidth = 1.2;
            for (let i = 0; i < 80; i++) {
                const x = ((i * 79 + t * 110) % (w + 100)) - 50;
                const y = ((i * 53 + t * 540) % (h + 60)) - 30;
                ctx.beginPath();
                ctx.moveTo(x, y);
                ctx.lineTo(x - 6, y + 22);
                ctx.stroke();
            }
            // Subtle distant storm shimmer every ~11s
            const cyc = t % 11.0;
            if (cyc < 0.22) {
                ctx.fillStyle = accent;
                ctx.globalAlpha = Math.sin((cyc / 0.22) * Math.PI) * 0.14;
                ctx.fillRect(0, 0, w, h * 0.65);
            }
            ctx.restore();
        },

        _drawAuroraWaves(ctx, w, h, t, c1, c2) {
            ctx.save();
            ctx.globalCompositeOperation = 'screen';
            for (let i = 0; i < 3; i++) {
                const yBase = h * (0.2 + i * 0.12);
                const g = ctx.createLinearGradient(0, yBase - 60, 0, yBase + 90);
                g.addColorStop(0, 'rgba(0,0,0,0)');
                g.addColorStop(0.5, i % 2 === 0 ? c1 : c2);
                g.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.fillStyle = g;
                ctx.globalAlpha = 0.18;
                ctx.beginPath();
                ctx.moveTo(0, yBase + 80);
                for (let x = 0; x <= w; x += 60) {
                    const y = yBase + Math.sin(x * 0.004 + t * (0.45 + i * 0.15) + i * 2) * 34;
                    ctx.lineTo(x, y);
                }
                ctx.lineTo(w, yBase + 90);
                ctx.closePath();
                ctx.fill();
            }
            ctx.restore();
        },
    };

    // =========================================================================
    // ENGINE CONTROLLER (VIDEO + 4K PHOTO + 60FPS FX + MESSAGE-SEND DRIFT)
    // =========================================================================
    const AUTO_ROTATE_MS = 10 * 60 * 1000;
    const LOCK_KEY = 'aura_wallpaper_locked_v2';
    const AUTO_KEY = 'aura_wallpaper_autorotate_v2';
    const AUDIENCE_KEY = 'aura_wallpaper_audience_v2';

    const DRIFT_MODES = ['right', 'left', '360'];

    const Engine = {
        catalog: CATALOG,
        activeSpec: CATALOG[1] || CATALOG[0],
        stageEl: null,
        imgA: null,
        imgB: null,
        videoEl: null,
        canvasEl: null,
        canvasCtx: null,
        activeImgSlot: 'A',
        glintEl: null,
        rafId: 0,
        lastTs: 0,
        targetScroll: 0,
        smoothScroll: 0,
        clickImpulse: 0,
        clickX: 0.5,
        clickY: 0.45,
        intensity: 1.0,
        autoTimer: null,
        driftState: { active: false, mode: 'right', startTs: 0, duration: 2.6, progress: 0, seq: 0 },

        isLocked() { try { return localStorage.getItem(LOCK_KEY) === '1'; } catch (_) { return false; } },
        isAutoRotateEnabled() {
            try {
                if (this.isLocked()) return false;
                const raw = localStorage.getItem(AUTO_KEY);
                return raw === null ? true : raw === '1';
            } catch (_) { return true; }
        },
        setLocked(locked) {
            try {
                localStorage.setItem(LOCK_KEY, locked ? '1' : '0');
                localStorage.setItem(AUTO_KEY, locked ? '0' : '1');
            } catch (_) {}
            this._syncAutoRotateTimer();
            return this.isLocked();
        },
        setAutoRotate(enabled) {
            try {
                localStorage.setItem(AUTO_KEY, enabled ? '1' : '0');
                localStorage.setItem(LOCK_KEY, enabled ? '0' : '1');
            } catch (_) {}
            this._syncAutoRotateTimer();
            return this.isAutoRotateEnabled();
        },
        getPreferredAudience() { try { return localStorage.getItem(AUDIENCE_KEY) || 'all'; } catch (_) { return 'all'; } },
        setPreferredAudience(aud) { try { localStorage.setItem(AUDIENCE_KEY, String(aud || 'all')); } catch (_) {} },

        getSmartInitialWallpaperId() {
            return 'space_rot_01'; // NASA Rotating Earth at Night (Universal Flagship First-Open Space Scene)
        },

        pickNextSmartWallpaperId(currentId, preferredCategory) {
            const cat = preferredCategory || this.getPreferredAudience() || 'all';
            let pool = CATALOG.filter(w => w.id !== 'obsidian');
            if (cat && cat !== 'all') {
                const sub = pool.filter(w => w.category === cat || w.audience === cat);
                if (sub.length) pool = sub;
            }
            const curIdx = pool.findIndex(w => w.id === currentId);
            if (curIdx >= 0) return pool[(curIdx + 1) % pool.length].id;
            return pool[0] ? pool[0].id : 'space_rot_01';
        },

        // Triggered EVERY TIME user sends a message to AURA (or clicks Test Drift!)
        triggerCarDrift(forceMode) {
            if (!this.activeSpec || this.activeSpec.fx !== 'car_road_drift') return null;
            const mode = forceMode || DRIFT_MODES[this.driftState.seq % DRIFT_MODES.length];
            this.driftState.seq += 1;
            this.driftState.active = true;
            this.driftState.mode = mode;
            this.driftState.startTs = performance.now();
            this.driftState.duration = mode === '360' ? 2.85 : 2.35;
            this.driftState.progress = 0;
            this.clickImpulse = 1.0;
            this._ensureLoop();
            return mode;
        },

        _syncAutoRotateTimer() {
            if (this.autoTimer) { clearInterval(this.autoTimer); this.autoTimer = null; }
            if (!this.isAutoRotateEnabled()) return;
            this.autoTimer = setInterval(() => {
                if (document.hidden || this.isLocked() || !this.isAutoRotateEnabled()) return;
                if (typeof global.applyCuratedWallpaper === 'function') {
                    global.applyCuratedWallpaper(this.pickNextSmartWallpaperId(this.activeSpec ? this.activeSpec.id : '', this.getPreferredAudience()), { fromAutoRotate: true });
                }
            }, AUTO_ROTATE_MS);
        },

        _resizeCanvas() {
            if (!this.canvasEl) return;
            const dpr = Math.min(1.5, window.devicePixelRatio || 1);
            const w = Math.max(320, Math.round(window.innerWidth * dpr));
            const h = Math.max(240, Math.round(window.innerHeight * dpr));
            if (this.canvasEl.width !== w || this.canvasEl.height !== h) {
                this.canvasEl.width = w;
                this.canvasEl.height = h;
            }
        },

        init() {
            if (this.stageEl) return;
            const layer = document.getElementById('auraWallpaperLayer');
            if (!layer) return;

            const oldCanvas = document.getElementById('auraLiveWallpaperCanvas');
            if (oldCanvas) oldCanvas.style.display = 'none';

            let stage = document.getElementById('auraPhotoWallpaperStage');
            if (!stage) {
                stage = document.createElement('div');
                stage.id = 'auraPhotoWallpaperStage';
                stage.style.cssText = 'position:absolute; inset:-8%; width:116%; height:116%; pointer-events:none; overflow:hidden; will-change:transform; transform:translate3d(0,0,0) scale(1.06);';

                const makeImg = (id) => {
                    const im = document.createElement('img');
                    im.id = id;
                    im.alt = '';
                    im.decoding = 'async';
                    im.referrerPolicy = 'no-referrer';
                    im.style.cssText = 'position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:center; opacity:0; transition:opacity 0.75s cubic-bezier(0.22,1,0.36,1), filter 0.5s ease; pointer-events:none; user-select:none; will-change:transform;';
                    im.onerror = () => { im.style.opacity = '0'; };
                    return im;
                };
                this.imgA = makeImg('auraWpImgA');
                this.imgB = makeImg('auraWpImgB');

                const vid = document.createElement('video');
                vid.id = 'auraWpVideo';
                vid.muted = true;
                vid.loop = true;
                vid.autoplay = true;
                vid.playsInline = true;
                vid.preload = 'metadata';
                vid.setAttribute('muted', '');
                vid.setAttribute('playsinline', '');
                vid.style.cssText = 'position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:0; transition:opacity 0.8s ease; pointer-events:none; display:none;';
                vid.oncanplay = () => {
                    if (this.activeSpec && this.activeSpec.video && vid.src === this.activeSpec.video) {
                        vid.style.opacity = '1';
                        vid.play().catch(() => {});
                    }
                };
                vid.onerror = () => { vid.style.opacity = '0'; vid.style.display = 'none'; };
                this.videoEl = vid;

                const cv = document.createElement('canvas');
                cv.id = 'auraWpLiveCanvas';
                cv.style.cssText = 'position:absolute; inset:0; width:100%; height:100%; pointer-events:none; display:block;';
                this.canvasEl = cv;
                this.canvasCtx = cv.getContext('2d');

                const glint = document.createElement('div');
                glint.id = 'auraWpOpticalGlint';
                glint.style.cssText = 'position:absolute; inset:0; pointer-events:none; opacity:0.18; mix-blend-mode:screen;';
                this.glintEl = glint;

                stage.appendChild(this.imgA);
                stage.appendChild(this.imgB);
                stage.appendChild(vid);
                stage.appendChild(cv);
                stage.appendChild(glint);
                layer.appendChild(stage);
            }
            this.stageEl = stage;
            this._resizeCanvas();
            window.addEventListener('resize', () => this._resizeCanvas(), { passive: true });

            try {
                const savedInt = parseFloat(localStorage.getItem('aura_wallpaper_scroll_intensity') || '1.0');
                if (Number.isFinite(savedInt)) this.intensity = Math.max(0.2, Math.min(2.2, savedInt));
            } catch (_) {}

            window.addEventListener('wheel', (e) => {
                this.targetScroll += (e.deltaY || 0) * 0.0024 * this.intensity;
                this.clickImpulse = Math.min(1.0, this.clickImpulse + 0.16);
                this._ensureLoop();
            }, { passive: true });

            window.addEventListener('pointerdown', (e) => {
                if (!this.activeSpec || this.activeSpec.engine === 'none') return;
                const vw = Math.max(1, window.innerWidth);
                const vh = Math.max(1, window.innerHeight);
                this.clickX = Math.max(0.1, Math.min(0.9, (e.clientX || vw * 0.5) / vw));
                this.clickY = Math.max(0.1, Math.min(0.9, (e.clientY || vh * 0.5) / vh));
                this.clickImpulse = 0.85;
                this._ensureLoop();
            }, { passive: true });

            // Global event hook so ANY message sent to AURA triggers car drift!
            window.addEventListener('aura:message-sent', () => this.triggerCarDrift());

            document.addEventListener('visibilitychange', () => {
                if (!document.hidden && this.activeSpec && this.activeSpec.engine !== 'none') {
                    this.lastTs = performance.now();
                    if (this.videoEl && this.activeSpec.video) this.videoEl.play().catch(() => {});
                    this._ensureLoop();
                }
            });
            this._syncAutoRotateTimer();
        },

        setIntensity(val) {
            const num = Math.max(0.2, Math.min(2.2, parseFloat(val || '1.0')));
            this.intensity = Number.isFinite(num) ? num : 1.0;
            try { localStorage.setItem('aura_wallpaper_scroll_intensity', String(this.intensity)); } catch (_) {}
            return this.intensity;
        },

        setActive(wallId) {
            this.init();
            const found = CATALOG.find(w => w.id === wallId) || CATALOG[0];
            this.activeSpec = found;
            this.driftState.active = false;
            const layer = document.getElementById('auraWallpaperLayer');

            if (!found || found.engine === 'none') {
                if (this.stageEl) this.stageEl.style.display = 'none';
                if (this.videoEl) { try { this.videoEl.pause(); } catch (_) {} this.videoEl.style.display = 'none'; }
                if (this.rafId) { cancelAnimationFrame(this.rafId); this.rafId = 0; }
                return found;
            }
            if (layer) {
                layer.style.backgroundImage = `radial-gradient(circle at 50% 35%, ${found.g || 'rgba(122,162,255,0.2)'}, ${found.bg || '#05060a'})`;
                layer.style.opacity = '1';
            }
            if (this.stageEl) {
                this.stageEl.style.display = 'block';
                const nextSlot = this.activeImgSlot === 'A' ? 'B' : 'A';
                const inImg = nextSlot === 'A' ? this.imgA : this.imgB;
                const outImg = nextSlot === 'A' ? this.imgB : this.imgA;
                this.activeImgSlot = nextSlot;
                const dimPhotoFor3D = (found.fx === 'earth_3d_rotate' || found.fx === 'rotate_flames');

                if (inImg && found.photo) {
                    inImg.style.opacity = '0';
                    inImg.style.transform = 'none';
                    inImg.style.filter = found.filter || 'contrast(1.06) saturate(1.14)';
                    const reveal = () => {
                        if (this.activeSpec && this.activeSpec.id === found.id) {
                            inImg.style.opacity = dimPhotoFor3D ? '0.26' : '1';
                            if (outImg) outImg.style.opacity = '0';
                        }
                    };
                    inImg.onload = reveal;
                    if (inImg.src.endsWith(found.photo) && inImg.complete && inImg.naturalWidth > 0) {
                        reveal();
                    } else {
                        inImg.src = found.photo;
                    }
                }

                if (this.videoEl) {
                    if (found.video) {
                        this.videoEl.style.display = 'block';
                        this.videoEl.style.opacity = '0';
                        if (this.videoEl.src !== found.video) {
                            this.videoEl.src = found.video;
                            this.videoEl.load();
                        } else {
                            this.videoEl.style.opacity = '1';
                        }
                        this.videoEl.play().catch(() => {});
                    } else {
                        try { this.videoEl.pause(); } catch (_) {}
                        this.videoEl.style.opacity = '0';
                        this.videoEl.style.display = 'none';
                    }
                }

                if (this.canvasEl) {
                    this.canvasEl.style.display = 'block';
                    this._resizeCanvas();
                }
            }
            this._ensureLoop();
            return found;
        },

        hideForCustomImage() {
            if (this.stageEl) this.stageEl.style.display = 'none';
            if (this.videoEl) { try { this.videoEl.pause(); } catch (_) {} }
            if (this.rafId) { cancelAnimationFrame(this.rafId); this.rafId = 0; }
        },

        _ensureLoop() {
            if (this.rafId || !this.activeSpec || this.activeSpec.engine === 'none') return;
            this.lastTs = performance.now();
            const step = (now) => {
                this.rafId = 0;
                if (document.hidden || !this.activeSpec || this.activeSpec.engine === 'none') return;
                const dt = Math.min(0.05, Math.max(0.004, (now - this.lastTs) / 1000));
                this.lastTs = now;
                const tSec = now * 0.001;
                const spec = this.activeSpec;

                this.smoothScroll += (this.targetScroll - this.smoothScroll) * Math.min(1, dt * 6.5);
                this.clickImpulse = Math.max(0, this.clickImpulse - dt * 1.35);

                // Update Active Car Drift Progress
                if (this.driftState.active) {
                    const elapsed = (now - this.driftState.startTs) / 1000;
                    this.driftState.progress = Math.min(1, elapsed / this.driftState.duration);
                    if (this.driftState.progress >= 1) this.driftState.active = false;
                }

                // Apply Tailored Per-Effect Image Motion!
                const activeImg = this.activeImgSlot === 'A' ? this.imgA : this.imgB;
                if (activeImg) {
                    if (spec.fx === 'rotate_photo') {
                        const deg = (tSec * 5.5 + this.smoothScroll * 12) % 360;
                        activeImg.style.transform = `scale(1.32) rotate(${deg.toFixed(2)}deg)`;
                    } else if (spec.fx === 'car_road_drift') {
                        // Continuous driving road bounce + Live Message-Send Drift (Left / Right / 360°!)
                        const roadBounceY = Math.sin(tSec * 14) * 2.2;
                        const cruiseX = Math.sin(tSec * 0.85) * 14;
                        let dx = cruiseX;
                        let dy = roadBounceY;
                        let rotDeg = Math.sin(tSec * 0.85) * 0.9;
                        let sc = 1.08 + Math.sin(tSec * 1.9) * 0.015;

                        if (this.driftState.active) {
                            const p = this.driftState.progress;
                            const env = Math.sin(p * Math.PI);
                            if (this.driftState.mode === 'right') {
                                dx += env * 95;
                                dy -= env * 14;
                                rotDeg += env * 14;
                                sc += env * 0.09;
                            } else if (this.driftState.mode === 'left') {
                                dx -= env * 95;
                                dy -= env * 14;
                                rotDeg -= env * 14;
                                sc += env * 0.09;
                            } else if (this.driftState.mode === '360') {
                                // Smooth full 360-degree donut spin!
                                const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
                                rotDeg = eased * 360;
                                dx += Math.sin(p * Math.PI * 2) * 58;
                                sc += env * 0.14;
                            }
                        }
                        activeImg.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rotDeg.toFixed(2)}deg) scale(${sc.toFixed(4)})`;
                    } else if (spec.fx === 'car_parked_blink') {
                        // Parked stationary ("isko sirf khda rehne de bass") — zero road motion!
                        activeImg.style.transform = 'scale(1.03)';
                    } else {
                        const px = Math.sin(this.smoothScroll * 0.65 + tSec * 0.2) * 12 * this.intensity;
                        const py = Math.cos(this.smoothScroll * 0.5 + tSec * 0.16) * 9 * this.intensity;
                        activeImg.style.transform = `translate3d(${px.toFixed(1)}px, ${py.toFixed(1)}px, 0) scale(1.06)`;
                    }
                }

                if (this.videoEl && spec.video && !this.videoEl.paused) {
                    const vel = Math.min(1.2, Math.abs(this.targetScroll - this.smoothScroll) * 1.8);
                    try { this.videoEl.playbackRate = Math.max(0.95, Math.min(2.0, 1.0 + vel)); } catch (_) {}
                }

                if (this.canvasCtx && this.canvasEl) {
                    FxRenderer.draw(
                        spec,
                        this.canvasCtx,
                        this.canvasEl.width,
                        this.canvasEl.height,
                        tSec,
                        dt,
                        this.smoothScroll,
                        this.clickImpulse,
                        this.driftState
                    );
                }

                this.rafId = requestAnimationFrame(step);
            };
            this.rafId = requestAnimationFrame(step);
        },

        getPreviewDataUrl(wallId) {
            const spec = CATALOG.find(w => w.id === wallId) || CATALOG[0];
            if (spec && spec.thumb) return spec.thumb;
            if (spec && spec.photo) return spec.photo;
            return '';
        },

        getTierSignatureWallpaperId() {
            return 'space_rot_01';
        },
    };

    global.AURA_WALLPAPERS_100 = CATALOG;
    global.AURA_WALLPAPERS_150 = CATALOG;
    global.AuraWallpaperEngine = Engine;
})(window);
