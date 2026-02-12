/**
 * SwarmMind - Multi-Robot Negotiation Platform
 * Frontend with Chat UI + Polished 3D Multi-Robot Visualization
 */

const API_BASE = window.location.hostname === 'localhost' && window.location.port === ''
    ? '' : (window.location.port === '3000' ? 'http://localhost:8000' : 'http://localhost:8000');

const WS_BASE = API_BASE.replace('http', 'ws') || `ws://${window.location.host}`;

// Constants
const TABLE_HEIGHT = 0.25;
const TABLE_TOP = TABLE_HEIGHT + 0.015 + 0.016; // table surface + half cube height
const ROBOT_SCALE = 1.7;

/**
 * Enhanced Multi-Robot 3D Visualization
 */
class SwarmVisualizer {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.robots = {};
        this.robotLabels = {};
        this.items = {};
        this.zones = {};
        this.particles = [];
        this.animationId = null;
        this.clock = new THREE.Clock();
        this.controls = null;

        // Track which items are held by which robots (for visual attachment)
        this.heldItems = {}; // robotId -> itemId

        this.init();
    }

    init() {
        this.container.classList.add('active');

        // Scene with fog for depth
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x0a0a1a);
        this.scene.fog = new THREE.Fog(0x0a0a1a, 2.0, 5);

        // Camera - wider view to show all 3 tables
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        this.camera = new THREE.PerspectiveCamera(55, width / height, 0.1, 1000);
        this.camera.position.set(0.6, 0.7, 1.3);
        this.camera.lookAt(0.6, 0.15, 0.15);

        // Renderer with better quality
        this.renderer = new THREE.WebGLRenderer({
            antialias: true,
            alpha: true,
            powerPreference: 'high-performance'
        });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.renderer.shadowMap.enabled = true;
        this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
        this.renderer.toneMappingExposure = 1.2;
        this.container.appendChild(this.renderer.domElement);

        // Orbit controls
        if (typeof THREE.OrbitControls !== 'undefined') {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
            this.controls.minDistance = 0.5;
            this.controls.maxDistance = 3;
            this.controls.maxPolarAngle = Math.PI / 2.1;
            this.controls.target.set(0.6, 0.15, 0.15);
        }

        // Lights
        this.setupLighting();

        // Create scene elements
        this.createEnvironment();
        this.createWarehouse();
        this.createRobots();
        this.createItems();
        this.createZones();

        // Start render loop
        this.animate();
        window.addEventListener('resize', () => this.onResize());
    }

    setupLighting() {
        // Ambient light
        const ambientLight = new THREE.AmbientLight(0x404060, 0.4);
        this.scene.add(ambientLight);

        // Hemisphere light for natural sky/ground color
        const hemiLight = new THREE.HemisphereLight(0x6060a0, 0x202040, 0.5);
        this.scene.add(hemiLight);

        // Main directional light (sun)
        const mainLight = new THREE.DirectionalLight(0xffffff, 1.0);
        mainLight.position.set(2, 3, 1);
        mainLight.castShadow = true;
        mainLight.shadow.mapSize.width = 2048;
        mainLight.shadow.mapSize.height = 2048;
        mainLight.shadow.camera.near = 0.1;
        mainLight.shadow.camera.far = 10;
        mainLight.shadow.camera.left = -2;
        mainLight.shadow.camera.right = 2;
        mainLight.shadow.camera.top = 2;
        mainLight.shadow.camera.bottom = -2;
        mainLight.shadow.bias = -0.0001;
        this.scene.add(mainLight);

        // Fill light
        const fillLight = new THREE.DirectionalLight(0x4060ff, 0.3);
        fillLight.position.set(-1, 1, -1);
        this.scene.add(fillLight);

        // Accent point lights for tables
        const itemsLight = new THREE.PointLight(0xffffff, 0.3, 0.6);
        itemsLight.position.set(0.2, 0.5, 0);
        this.scene.add(itemsLight);

        const packingLight = new THREE.PointLight(0xffaa00, 0.5, 0.6);
        packingLight.position.set(0.6, 0.5, 0);
        this.scene.add(packingLight);

        const shippingLight = new THREE.PointLight(0x00aaff, 0.5, 0.6);
        shippingLight.position.set(1.0, 0.5, 0);
        this.scene.add(shippingLight);
    }

    createEnvironment() {
        // Gradient background plane (far)
        const bgGeom = new THREE.PlaneGeometry(10, 10);
        const bgMat = new THREE.ShaderMaterial({
            uniforms: {
                topColor: { value: new THREE.Color(0x1a1a3a) },
                bottomColor: { value: new THREE.Color(0x0a0a1a) }
            },
            vertexShader: `
                varying vec2 vUv;
                void main() {
                    vUv = uv;
                    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
                }
            `,
            fragmentShader: `
                uniform vec3 topColor;
                uniform vec3 bottomColor;
                varying vec2 vUv;
                void main() {
                    gl_FragColor = vec4(mix(bottomColor, topColor, vUv.y), 1.0);
                }
            `,
            side: THREE.BackSide
        });
        const bg = new THREE.Mesh(bgGeom, bgMat);
        bg.position.set(0.6, 0, -2);
        this.scene.add(bg);

        // Subtle grid
        const gridHelper = new THREE.GridHelper(3, 30, 0x2a2a4a, 0x1a1a3a);
        gridHelper.position.x = 0.5;
        gridHelper.position.y = 0.001;
        this.scene.add(gridHelper);
    }

    createWarehouse() {
        // Floor with reflections
        const floorGeom = new THREE.PlaneGeometry(3, 2);
        const floorMat = new THREE.MeshStandardMaterial({
            color: 0x1a1a2e,
            metalness: 0.3,
            roughness: 0.8
        });
        const floor = new THREE.Mesh(floorGeom, floorMat);
        floor.rotation.x = -Math.PI / 2;
        floor.position.y = 0;
        floor.receiveShadow = true;
        this.scene.add(floor);

        // Three distinct tables: Items shelf, Packing station, Shipping zone
        this.createTable(0.2, 0, 0, 'ITEMS SHELF', 0x3a3a4a);
        this.createTable(0.6, 0, 0, 'PACKING STATION', 0xffaa00);
        this.createTable(1.0, 0, 0, 'SHIPPING ZONE', 0x00aaff);

        // Decorative elements
        this.createDecorations();
    }

    createTable(x, y, z, label, labelColor) {
        const group = new THREE.Group();

        // Table frame - modern metal look
        const frameMat = new THREE.MeshStandardMaterial({
            color: 0x404050,
            metalness: 0.8,
            roughness: 0.3
        });

        // Four legs
        const legGeom = new THREE.CylinderGeometry(0.008, 0.008, TABLE_HEIGHT, 8);
        const legPositions = [[-0.15, -0.18], [0.15, -0.18], [-0.15, 0.18], [0.15, 0.18]];
        legPositions.forEach(([px, pz]) => {
            const leg = new THREE.Mesh(legGeom, frameMat);
            leg.position.set(px, TABLE_HEIGHT / 2, pz);
            leg.castShadow = true;
            group.add(leg);
        });

        // Table top
        const tableMat = new THREE.MeshStandardMaterial({
            color: 0x3a3a4a,
            metalness: 0.2,
            roughness: 0.6
        });
        const tableGeom = new THREE.BoxGeometry(0.36, 0.015, 0.42);
        const tableTop = new THREE.Mesh(tableGeom, tableMat);
        tableTop.position.y = TABLE_HEIGHT;
        tableTop.receiveShadow = true;
        tableTop.castShadow = true;
        group.add(tableTop);

        // Colored edge strip for identification
        const edgeMat = new THREE.MeshStandardMaterial({
            color: labelColor,
            emissive: labelColor,
            emissiveIntensity: 0.3,
            metalness: 0.5,
            roughness: 0.4
        });
        const edgeGeom = new THREE.BoxGeometry(0.36, 0.005, 0.005);
        const frontEdge = new THREE.Mesh(edgeGeom, edgeMat);
        frontEdge.position.set(0, TABLE_HEIGHT + 0.008, 0.21);
        group.add(frontEdge);
        const backEdge = new THREE.Mesh(edgeGeom, edgeMat);
        backEdge.position.set(0, TABLE_HEIGHT + 0.008, -0.21);
        group.add(backEdge);

        // Floating label above table using a small plane with canvas texture
        const canvas = document.createElement('canvas');
        canvas.width = 256;
        canvas.height = 64;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = 'transparent';
        ctx.clearRect(0, 0, 256, 64);
        ctx.font = 'bold 28px Arial';
        ctx.textAlign = 'center';
        ctx.fillStyle = '#' + labelColor.toString(16).padStart(6, '0');
        ctx.fillText(label, 128, 40);

        const labelTexture = new THREE.CanvasTexture(canvas);
        const labelMat = new THREE.MeshBasicMaterial({
            map: labelTexture,
            transparent: true,
            side: THREE.DoubleSide,
            depthWrite: false
        });
        const labelGeom = new THREE.PlaneGeometry(0.3, 0.075);
        const labelMesh = new THREE.Mesh(labelGeom, labelMat);
        labelMesh.position.set(0, TABLE_HEIGHT + 0.12, 0);
        labelMesh.rotation.y = 0; // Face the camera
        group.add(labelMesh);

        group.position.set(x, y, z);
        this.scene.add(group);
    }

    createDecorations() {
        // Direction arrows on floor between tables
        const arrowMat = new THREE.MeshBasicMaterial({
            color: 0x5a5a7a,
            transparent: true,
            opacity: 0.5
        });

        // Arrows from Items -> Packing -> Shipping
        const arrowPositions = [0.38, 0.42, 0.78, 0.82];
        for (const ax of arrowPositions) {
            const arrowGeom = new THREE.BufferGeometry();
            const vertices = new Float32Array([
                0, 0, 0.015,
                0.03, 0, 0,
                0, 0, -0.015
            ]);
            arrowGeom.setAttribute('position', new THREE.BufferAttribute(vertices, 3));
            const arrow = new THREE.Mesh(arrowGeom, arrowMat);
            arrow.position.set(ax, 0.002, 0);
            this.scene.add(arrow);
        }
    }

    createRobots() {
        // Robots on the GROUND (y=0), tall enough to reach table height
        // Robots stand IN FRONT of their respective tables (z=0.35, outside table edge at z=0.21)
        const robotConfigs = {
            picker: { color: 0xff6600, emissive: 0xff3300, position: { x: 0.2, y: 0, z: 0.35 }, label: 'PICKER' },
            packer: { color: 0x3366ff, emissive: 0x1133ff, position: { x: 0.6, y: 0, z: 0.35 }, label: 'PACKER' },
            transport: { color: 0x33cc33, emissive: 0x11aa11, position: { x: 1.0, y: 0, z: 0.35 }, label: 'TRANSPORT' }
        };

        for (const [id, config] of Object.entries(robotConfigs)) {
            const robot = this.createRobot(config.color, config.emissive, config.label);
            robot.position.set(config.position.x, config.position.y, config.position.z);
            robot.scale.set(ROBOT_SCALE, ROBOT_SCALE, ROBOT_SCALE);
            robot.userData.id = id;
            robot.userData.baseY = 0;
            this.robots[id] = robot;
            this.scene.add(robot);
        }
    }

    createRobot(color, emissiveColor, label) {
        const group = new THREE.Group();

        // Robot is taller now so arm reaches table height from ground
        // At scale 1.7: arm at local y=0.15 → world y = 0.255 ≈ table height
        const mainMat = new THREE.MeshStandardMaterial({
            color: 0x2a2a3a,
            metalness: 0.7,
            roughness: 0.3
        });

        const accentMat = new THREE.MeshStandardMaterial({
            color: color,
            emissive: emissiveColor,
            emissiveIntensity: 0.3,
            metalness: 0.5,
            roughness: 0.4
        });

        // Base platform with wheels
        const baseGeom = new THREE.CylinderGeometry(0.04, 0.045, 0.02, 16);
        const base = new THREE.Mesh(baseGeom, mainMat);
        base.position.y = 0.01;
        base.castShadow = true;
        group.add(base);

        // Wheel indicators
        const wheelMat = new THREE.MeshStandardMaterial({ color: 0x1a1a1a, metalness: 0.9, roughness: 0.2 });
        for (let i = 0; i < 4; i++) {
            const wheelGeom = new THREE.CylinderGeometry(0.01, 0.01, 0.008, 8);
            const wheel = new THREE.Mesh(wheelGeom, wheelMat);
            wheel.rotation.z = Math.PI / 2;
            const angle = (i / 4) * Math.PI * 2;
            wheel.position.set(Math.cos(angle) * 0.032, 0.005, Math.sin(angle) * 0.032);
            group.add(wheel);
        }

        // Main body - TALLER cylindrical column (was 0.08 high, now 0.12)
        const bodyGeom = new THREE.CylinderGeometry(0.028, 0.036, 0.12, 16);
        const body = new THREE.Mesh(bodyGeom, mainMat);
        body.position.y = 0.08; // center of 0.12 high cylinder, base at 0.02
        body.castShadow = true;
        group.add(body);

        // Accent ring at mid-body
        const ringGeom = new THREE.TorusGeometry(0.032, 0.003, 8, 32);
        const ring = new THREE.Mesh(ringGeom, accentMat);
        ring.rotation.x = Math.PI / 2;
        ring.position.y = 0.07;
        group.add(ring);

        // Upper body / shoulder section
        const upperBodyGeom = new THREE.CylinderGeometry(0.022, 0.028, 0.04, 16);
        const upperBody = new THREE.Mesh(upperBodyGeom, mainMat);
        upperBody.position.y = 0.16;
        upperBody.castShadow = true;
        group.add(upperBody);

        // Head/sensor dome
        const headGeom = new THREE.SphereGeometry(0.02, 16, 16, 0, Math.PI * 2, 0, Math.PI / 2);
        const head = new THREE.Mesh(headGeom, mainMat);
        head.position.y = 0.18;
        head.castShadow = true;
        group.add(head);

        // Eye/sensor
        const eyeGeom = new THREE.SphereGeometry(0.009, 16, 16);
        const eyeMat = new THREE.MeshStandardMaterial({
            color: color,
            emissive: color,
            emissiveIntensity: 0.8
        });
        const eye = new THREE.Mesh(eyeGeom, eyeMat);
        eye.position.set(0.015, 0.175, 0);
        group.add(eye);

        // Robot arm - extends in -z direction (toward the table behind the robot)
        // The arm pivots via rotation.x to reach up/down toward table surface
        const armGroup = new THREE.Group();

        // Shoulder joint
        const shoulderGeom = new THREE.SphereGeometry(0.008, 8, 8);
        const shoulder = new THREE.Mesh(shoulderGeom, mainMat);
        armGroup.add(shoulder);

        // Upper arm — extends in -z (toward table)
        const upperArmGeom = new THREE.BoxGeometry(0.007, 0.007, 0.035);
        const upperArm = new THREE.Mesh(upperArmGeom, accentMat);
        upperArm.position.z = -0.022;
        armGroup.add(upperArm);

        // Elbow joint
        const elbowGeom = new THREE.SphereGeometry(0.005, 8, 8);
        const elbow = new THREE.Mesh(elbowGeom, mainMat);
        elbow.position.z = -0.042;
        armGroup.add(elbow);

        // Lower arm/gripper
        const lowerArmGeom = new THREE.BoxGeometry(0.005, 0.005, 0.022);
        const lowerArm = new THREE.Mesh(lowerArmGeom, mainMat);
        lowerArm.position.set(0, 0, -0.055);
        armGroup.add(lowerArm);

        // Gripper fingers
        const fingerMat = new THREE.MeshStandardMaterial({ color: 0x505060, metalness: 0.8, roughness: 0.2 });
        const fingers = [];
        for (let i = -1; i <= 1; i += 2) {
            const fingerGeom = new THREE.BoxGeometry(0.003, 0.003, 0.01);
            const finger = new THREE.Mesh(fingerGeom, fingerMat);
            finger.position.set(i * 0.005, 0, -0.07);
            armGroup.add(finger);
            fingers.push(finger);
        }

        // Arm at shoulder height (local y=0.15, at scale 1.7 → 0.255 world ≈ table level)
        armGroup.position.set(0, 0.15, -0.01);
        group.add(armGroup);

        // Status indicator light
        const indicatorGeom = new THREE.SphereGeometry(0.004, 8, 8);
        const indicatorMat = new THREE.MeshBasicMaterial({ color: 0x00ff00 });
        const indicator = new THREE.Mesh(indicatorGeom, indicatorMat);
        indicator.position.set(-0.015, 0.19, 0);
        group.add(indicator);

        // Store references for animation
        group.userData = {
            arm: armGroup,
            fingers,
            eye,
            indicator,
            indicatorMat,
            color,
            label,
            accentMat,
            isHighlighted: false,
            bobOffset: Math.random() * Math.PI * 2,
            // Arm animation state
            armState: 'idle',        // 'idle' | 'reaching' | 'carrying' | 'placing'
            armTargetZ: 0,           // target rotation.z for arm
            armAnimStart: 0,         // animation start time
            heldItemId: null         // item currently held visually
        };

        return group;
    }

    createItems() {
        // Items sit on the first table (Items Shelf at x=0.2)
        const itemConfigs = {
            red_cube: { color: 0xff4444, position: { x: 0.15, y: TABLE_TOP, z: -0.1 } },
            blue_cube: { color: 0x4466ff, position: { x: 0.20, y: TABLE_TOP, z: 0.0 } },
            green_cube: { color: 0x44ff44, position: { x: 0.25, y: TABLE_TOP, z: 0.1 } }
        };

        for (const [id, config] of Object.entries(itemConfigs)) {
            const group = new THREE.Group();

            // Main cube
            const size = 0.032;
            const geom = new THREE.BoxGeometry(size, size, size);
            const mat = new THREE.MeshStandardMaterial({
                color: config.color,
                metalness: 0.2,
                roughness: 0.5,
                emissive: config.color,
                emissiveIntensity: 0.1
            });
            const mesh = new THREE.Mesh(geom, mat);
            mesh.castShadow = true;
            group.add(mesh);

            // Subtle glow underneath
            const glowGeom = new THREE.CircleGeometry(0.02, 16);
            const glowMat = new THREE.MeshBasicMaterial({
                color: config.color,
                transparent: true,
                opacity: 0.3
            });
            const glow = new THREE.Mesh(glowGeom, glowMat);
            glow.rotation.x = -Math.PI / 2;
            glow.position.y = -size/2 - 0.001;
            group.add(glow);

            group.position.set(config.position.x, config.position.y, config.position.z);
            group.userData = { color: config.color, originalY: config.position.y, isHeld: false };
            this.items[id] = group;
            this.scene.add(group);
        }
    }

    createZones() {
        // Zones are on top of packing table (x=0.6) and shipping table (x=1.0)
        const zoneTop = TABLE_HEIGHT + 0.008;
        const zoneConfigs = {
            packing_station: { color: 0xffaa00, position: { x: 0.6, y: zoneTop, z: 0 }, label: 'PACKING' },
            shipping_zone: { color: 0x00aaff, position: { x: 1.0, y: zoneTop, z: 0 }, label: 'SHIPPING' }
        };

        for (const [id, config] of Object.entries(zoneConfigs)) {
            const group = new THREE.Group();

            // Glowing zone indicator on table surface
            const platformGeom = new THREE.CylinderGeometry(0.07, 0.08, 0.005, 32);
            const platformMat = new THREE.MeshStandardMaterial({
                color: 0x2a2a3a,
                metalness: 0.5,
                roughness: 0.5
            });
            const platform = new THREE.Mesh(platformGeom, platformMat);
            platform.position.y = 0.003;
            platform.receiveShadow = true;
            group.add(platform);

            // Animated ring on table
            const ringGeom = new THREE.TorusGeometry(0.065, 0.004, 8, 64);
            const ringMat = new THREE.MeshBasicMaterial({
                color: config.color,
                transparent: true,
                opacity: 0.8
            });
            const ring = new THREE.Mesh(ringGeom, ringMat);
            ring.rotation.x = -Math.PI / 2;
            ring.position.y = 0.007;
            group.add(ring);

            // Holographic projection effect above table
            const holoGeom = new THREE.CylinderGeometry(0.05, 0.06, 0.002, 32, 1, true);
            const holoMat = new THREE.MeshBasicMaterial({
                color: config.color,
                transparent: true,
                opacity: 0.2,
                side: THREE.DoubleSide
            });
            const holo = new THREE.Mesh(holoGeom, holoMat);
            holo.position.y = 0.01;
            group.add(holo);

            group.position.set(config.position.x, config.position.y, config.position.z);
            group.userData = { ring, holo, color: config.color };
            this.zones[id] = group;
            this.scene.add(group);
        }
    }

    // ---- Robot position (on ground) ----

    updateRobotPosition(robotId, position, animate = true) {
        const robot = this.robots[robotId];
        if (!robot) return;

        const targetX = position[0];
        const targetZ = position[2];

        // Skip position update if robot is very close (avoid micro-jitter from state updates)
        const dx = targetX - robot.position.x;
        const dz = targetZ - robot.position.z;
        if (Math.abs(dx) < 0.01 && Math.abs(dz) < 0.01) return;

        if (animate) {
            this.animateRobotTo(robot, targetX, 0, targetZ);
        } else {
            robot.position.set(targetX, 0, targetZ);
        }
    }

    animateRobotTo(robot, targetX, targetY, targetZ, duration = 800) {
        const startX = robot.position.x;
        const startZ = robot.position.z;
        const baseY = 0; // Ground level
        const startTime = Date.now();

        // Calculate direction for robot rotation
        const dx = targetX - startX;
        const dz = targetZ - startZ;
        if (Math.abs(dx) > 0.01 || Math.abs(dz) > 0.01) {
            robot.rotation.y = Math.atan2(dx, dz);
        }

        const anim = () => {
            const elapsed = Date.now() - startTime;
            const t = Math.min(1, elapsed / duration);
            const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

            robot.position.x = startX + (targetX - startX) * eased;
            robot.position.z = startZ + (targetZ - startZ) * eased;

            if (t < 1) {
                robot.position.y = baseY + Math.sin(elapsed * 0.015) * 0.003;
                requestAnimationFrame(anim);
            } else {
                robot.position.y = baseY;
            }
        };
        anim();
    }

    // ---- Item position ----

    updateItemPosition(itemId, position) {
        const item = this.items[itemId];
        if (!item) return;

        // Don't move the item via backend coords if it's visually held by a robot
        // (we'll position it at the gripper in the animate loop)
        if (item.userData.isHeld) return;

        item.position.set(position[0], position[1], position[2]);
        item.userData.originalY = position[1];
    }

    // ---- Arm animation for pick/place ----

    animateArmPick(robotId, itemId) {
        const robot = this.robots[robotId];
        if (!robot) return;

        // Face the table (toward -z)
        robot.rotation.y = Math.PI;

        const ud = robot.userData;
        ud.armState = 'reaching';
        ud.armAnimStart = this.clock.getElapsedTime();
        ud.heldItemId = itemId;

        // Mark item as held so updateItemPosition doesn't override
        const item = this.items[itemId];
        if (item) {
            item.userData.isHeld = true;
        }

        // Track in our held map
        this.heldItems[robotId] = itemId;
    }

    animateArmPlace(robotId) {
        const robot = this.robots[robotId];
        if (!robot) return;

        // Face the table (toward -z)
        robot.rotation.y = Math.PI;

        const ud = robot.userData;
        ud.armState = 'placing';
        ud.armAnimStart = this.clock.getElapsedTime();

        // After placing animation completes, item will be released in animate loop
    }

    _releaseItem(robotId) {
        const robot = this.robots[robotId];
        if (!robot) return;

        const ud = robot.userData;
        const itemId = ud.heldItemId;
        if (itemId && this.items[itemId]) {
            this.items[itemId].userData.isHeld = false;
            this.items[itemId].userData.originalY = this.items[itemId].position.y;
        }
        ud.heldItemId = null;
        ud.armState = 'idle';
        delete this.heldItems[robotId];
    }

    // ---- Highlight / particles ----

    highlightRobot(robotId, highlight = true) {
        const robot = this.robots[robotId];
        if (robot) {
            robot.userData.isHighlighted = highlight;
            const { accentMat, indicatorMat } = robot.userData;

            if (highlight) {
                accentMat.emissiveIntensity = 0.8;
                indicatorMat.color.setHex(0x00ffff);
                robot.scale.set(ROBOT_SCALE * 1.08, ROBOT_SCALE * 1.08, ROBOT_SCALE * 1.08);
                this.createParticleBurst(robot.position, robot.userData.color);
            } else {
                accentMat.emissiveIntensity = 0.3;
                indicatorMat.color.setHex(0x00ff00);
                robot.scale.set(ROBOT_SCALE, ROBOT_SCALE, ROBOT_SCALE);
            }
        }
    }

    createParticleBurst(position, color) {
        const particleCount = 8;
        for (let i = 0; i < particleCount; i++) {
            const geom = new THREE.SphereGeometry(0.004, 4, 4);
            const mat = new THREE.MeshBasicMaterial({
                color: color,
                transparent: true,
                opacity: 1
            });
            const particle = new THREE.Mesh(geom, mat);
            particle.position.copy(position);
            particle.position.y += 0.15;

            const angle = (i / particleCount) * Math.PI * 2;
            particle.userData = {
                velocity: new THREE.Vector3(
                    Math.cos(angle) * 0.02,
                    0.03,
                    Math.sin(angle) * 0.02
                ),
                life: 1.0
            };

            this.particles.push(particle);
            this.scene.add(particle);
        }
    }

    highlightZone(zoneId, highlight = true) {
        const zone = this.zones[zoneId];
        if (zone) {
            const { ring, holo } = zone.userData;
            ring.material.opacity = highlight ? 1.0 : 0.8;
            holo.material.opacity = highlight ? 0.4 : 0.2;
            holo.scale.y = highlight ? 3 : 1;
        }
    }

    // ---- Reset ----

    reset() {
        const initialPositions = {
            picker: { x: 0.2, y: 0, z: 0.35 },
            packer: { x: 0.6, y: 0, z: 0.35 },
            transport: { x: 1.0, y: 0, z: 0.35 }
        };

        for (const [id, pos] of Object.entries(initialPositions)) {
            if (this.robots[id]) {
                this.robots[id].position.set(pos.x, pos.y, pos.z);
                this.robots[id].rotation.y = 0;
                this.robots[id].scale.set(ROBOT_SCALE, ROBOT_SCALE, ROBOT_SCALE);
                this.robots[id].userData.armState = 'idle';
                this.robots[id].userData.heldItemId = null;
                this.highlightRobot(id, false);
            }
        }

        const initialItemPositions = {
            red_cube: { x: 0.15, y: TABLE_TOP, z: -0.1 },
            blue_cube: { x: 0.20, y: TABLE_TOP, z: 0.0 },
            green_cube: { x: 0.25, y: TABLE_TOP, z: 0.1 }
        };

        for (const [id, pos] of Object.entries(initialItemPositions)) {
            if (this.items[id]) {
                this.items[id].position.set(pos.x, pos.y, pos.z);
                this.items[id].userData.isHeld = false;
                this.items[id].userData.originalY = pos.y;
            }
        }

        this.heldItems = {};

        // Clear particles
        this.particles.forEach(p => this.scene.remove(p));
        this.particles = [];
    }

    // ---- Main animation loop ----

    animate() {
        this.animationId = requestAnimationFrame(() => this.animate());

        const delta = this.clock.getDelta();
        const time = this.clock.getElapsedTime();

        // Update orbit controls
        if (this.controls) {
            this.controls.update();
        }

        // Animate robots
        for (const [id, robot] of Object.entries(this.robots)) {
            const ud = robot.userData;
            const { arm, fingers, eye, isHighlighted, bobOffset, armState, armAnimStart } = ud;

            if (arm) {
                const animElapsed = time - (armAnimStart || 0);

                // Arm now extends in -z (toward table). rotation.x pitches it:
                // rotation.x > 0 → arm tips downward toward table
                // rotation.x < 0 → arm tips upward away from table
                if (armState === 'idle') {
                    // Subtle idle sway
                    arm.rotation.x = Math.sin(time * 2 + bobOffset) * 0.05;
                    // Fingers open
                    if (fingers) {
                        fingers[0].position.x = -0.005;
                        fingers[1].position.x = 0.005;
                    }
                } else if (armState === 'reaching') {
                    // Phase 1 (0-0.5s): arm reaches down toward table surface
                    // Phase 2 (0.5-0.8s): fingers close (grip)
                    // Phase 3 (0.8-1.2s): arm lifts back to carry position
                    if (animElapsed < 0.5) {
                        const t = animElapsed / 0.5;
                        arm.rotation.x = 0.4 * t; // pitch down toward table
                    } else if (animElapsed < 0.8) {
                        arm.rotation.x = 0.4;
                        // Close fingers
                        if (fingers) {
                            const t = (animElapsed - 0.5) / 0.3;
                            fingers[0].position.x = -0.005 + 0.003 * t;
                            fingers[1].position.x = 0.005 - 0.003 * t;
                        }
                    } else if (animElapsed < 1.2) {
                        const t = (animElapsed - 0.8) / 0.4;
                        arm.rotation.x = 0.4 - 0.5 * t; // lift to carry position (-0.1)
                        if (fingers) {
                            fingers[0].position.x = -0.002;
                            fingers[1].position.x = 0.002;
                        }
                    } else {
                        // Done reaching → carrying
                        arm.rotation.x = -0.1;
                        ud.armState = 'carrying';
                        if (fingers) {
                            fingers[0].position.x = -0.002;
                            fingers[1].position.x = 0.002;
                        }
                    }
                } else if (armState === 'carrying') {
                    // Hold item, slight bob
                    arm.rotation.x = -0.1 + Math.sin(time * 3) * 0.02;
                    if (fingers) {
                        fingers[0].position.x = -0.002;
                        fingers[1].position.x = 0.002;
                    }
                } else if (armState === 'placing') {
                    // Phase 1 (0-0.5s): arm reaches down to table
                    // Phase 2 (0.5-0.8s): fingers open
                    // Phase 3 (0.8-1.2s): arm returns to idle
                    if (animElapsed < 0.5) {
                        const t = animElapsed / 0.5;
                        arm.rotation.x = -0.1 + 0.5 * t; // pitch down to table (0.4)
                    } else if (animElapsed < 0.8) {
                        arm.rotation.x = 0.4;
                        // Open fingers
                        if (fingers) {
                            const t = (animElapsed - 0.5) / 0.3;
                            fingers[0].position.x = -0.002 - 0.003 * t;
                            fingers[1].position.x = 0.002 + 0.003 * t;
                        }
                    } else if (animElapsed < 1.2) {
                        const t = (animElapsed - 0.8) / 0.4;
                        arm.rotation.x = 0.4 - 0.4 * t; // return to idle (0)
                        if (fingers) {
                            fingers[0].position.x = -0.005;
                            fingers[1].position.x = 0.005;
                        }
                    } else {
                        // Done placing → release item and go idle
                        this._releaseItem(id);
                    }
                }
            }

            // Position held item at gripper tip
            if (ud.heldItemId && this.items[ud.heldItemId]) {
                const item = this.items[ud.heldItemId];
                // Gripper tip is at local (0, 0, -0.07) in the arm group
                // Use getWorldPosition + manual offset based on arm rotation
                const gripperLocal = new THREE.Vector3(0, 0, -0.07);
                arm.localToWorld(gripperLocal);
                item.position.copy(gripperLocal);
                item.rotation.y = time * 0.5;
            }

            // Eye glow pulse when highlighted
            if (eye && isHighlighted) {
                eye.material.emissiveIntensity = 0.5 + Math.sin(time * 5) * 0.3;
            }
        }

        // Animate items (subtle float) — only if not held
        for (const [id, item] of Object.entries(this.items)) {
            if (item.userData.isHeld) continue;
            const baseY = item.userData.originalY || TABLE_TOP;
            item.position.y = baseY + Math.sin(time * 2) * 0.002;
            item.rotation.y = time * 0.5;
        }

        // Animate zones
        for (const [id, zone] of Object.entries(this.zones)) {
            const { ring, holo } = zone.userData;
            if (ring) ring.rotation.z = time * 0.5;
            if (holo) holo.rotation.y = time;
        }

        // Animate particles
        this.particles = this.particles.filter(particle => {
            particle.userData.life -= delta * 2;
            if (particle.userData.life <= 0) {
                this.scene.remove(particle);
                return false;
            }

            particle.position.add(particle.userData.velocity);
            particle.userData.velocity.y -= delta * 0.1;
            particle.material.opacity = particle.userData.life;
            particle.scale.setScalar(particle.userData.life);

            return true;
        });

        this.renderer.render(this.scene, this.camera);
    }

    onResize() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }
}

/**
 * Chat UI for Robot Dialogue
 */
class ChatUI {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.messageCount = 0;
    }

    addMessage(robotId, robotName, robotColor, text, action) {
        const placeholder = this.container.querySelector('.chat-placeholder');
        if (placeholder) placeholder.remove();

        const msg = document.createElement('div');
        msg.className = `chat-message robot-${robotId}`;

        const avatar = document.createElement('div');
        avatar.className = 'chat-avatar';
        avatar.style.background = robotColor;
        avatar.textContent = robotName[0];

        const content = document.createElement('div');
        content.className = 'chat-content';

        const header = document.createElement('div');
        header.className = 'chat-header';
        header.innerHTML = `<span class="chat-name" style="color:${robotColor}">${robotName}</span>`;

        const body = document.createElement('div');
        body.className = 'chat-body';
        body.textContent = text;

        if (action && action.type) {
            const actionBadge = document.createElement('span');
            actionBadge.className = `chat-action action-${action.type}`;
            actionBadge.textContent = action.type.toUpperCase();
            if (action.target) {
                actionBadge.textContent += ` \u2192 ${action.target}`;
            }
            body.appendChild(document.createElement('br'));
            body.appendChild(actionBadge);
        }

        content.appendChild(header);
        content.appendChild(body);
        msg.appendChild(avatar);
        msg.appendChild(content);

        this.container.appendChild(msg);
        this.container.scrollTop = this.container.scrollHeight;

        this.messageCount++;

        msg.style.opacity = '0';
        msg.style.transform = 'translateY(10px)';
        requestAnimationFrame(() => {
            msg.style.transition = 'all 0.3s ease';
            msg.style.opacity = '1';
            msg.style.transform = 'translateY(0)';
        });
    }

    clear() {
        this.container.innerHTML = '<div class="chat-placeholder">Robots will negotiate here...</div>';
        this.messageCount = 0;
    }
}

/**
 * Fleet Status UI
 */
class FleetUI {
    constructor() {
        this.cards = {
            picker: document.querySelector('.robot-card[data-robot="picker"]'),
            packer: document.querySelector('.robot-card[data-robot="packer"]'),
            transport: document.querySelector('.robot-card[data-robot="transport"]')
        };
    }

    updateRobot(robotId, status, heldItem) {
        const card = this.cards[robotId];
        if (!card) return;

        const statusEl = card.querySelector('.robot-status');
        const heldEl = card.querySelector('.robot-held');

        statusEl.textContent = status.charAt(0).toUpperCase() + status.slice(1);
        statusEl.className = `robot-status status-${status}`;

        heldEl.textContent = heldItem || '-';
    }

    highlightSpeaker(robotId) {
        for (const [id, card] of Object.entries(this.cards)) {
            card.classList.toggle('speaking', id === robotId);
        }
    }

    reset() {
        for (const card of Object.values(this.cards)) {
            card.querySelector('.robot-status').textContent = 'Idle';
            card.querySelector('.robot-status').className = 'robot-status';
            card.querySelector('.robot-held').textContent = '-';
            card.classList.remove('speaking');
        }
    }
}

/**
 * Main Application
 */
class SwarmMindApp {
    constructor() {
        this.visualizer = null;
        this.chatUI = null;
        this.fleetUI = null;
        this.websocket = null;
        this.isRunning = false;

        this.init();
    }

    async init() {
        this.visualizer = new SwarmVisualizer('simulationCanvas');
        this.chatUI = new ChatUI('chatLog');
        this.fleetUI = new FleetUI();

        this.bindEvents();
        this.checkHealth();
    }

    async checkHealth() {
        try {
            const response = await fetch(`${API_BASE}/health`);
            const data = await response.json();
            console.log('Backend connected:', data);
        } catch (error) {
            console.warn('Backend not available:', error);
        }
    }

    bindEvents() {
        document.getElementById('startBtn').addEventListener('click', () => this.startSwarm());
        document.getElementById('resetBtn').addEventListener('click', () => this.reset());

        document.getElementById('goalInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.startSwarm();
        });
    }

    async startSwarm() {
        if (this.isRunning) return;

        const goal = document.getElementById('goalInput').value.trim();
        if (!goal) {
            alert('Please enter a goal for the robot team');
            return;
        }

        this.isRunning = true;
        document.getElementById('startBtn').disabled = true;
        document.getElementById('startBtn').textContent = 'Running...';

        this.chatUI.clear();
        this.fleetUI.reset();
        this.updateMetrics(0, 0, 0, 'In Progress');

        this.connectWebSocket(goal);
    }

    connectWebSocket(goal) {
        const wsUrl = `${WS_BASE}/ws/swarm`;
        console.log('Connecting to WebSocket:', wsUrl);

        this.websocket = new WebSocket(wsUrl);

        this.websocket.onopen = () => {
            console.log('WebSocket connected');
            this.websocket.send(JSON.stringify({
                action: 'start',
                goal: goal
            }));
        };

        this.websocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        };

        this.websocket.onerror = (error) => {
            console.error('WebSocket error:', error);
            this.isRunning = false;
            document.getElementById('startBtn').disabled = false;
            document.getElementById('startBtn').textContent = 'Start Swarm';
        };

        this.websocket.onclose = () => {
            console.log('WebSocket closed');
            this.isRunning = false;
            document.getElementById('startBtn').disabled = false;
            document.getElementById('startBtn').textContent = 'Start Swarm';
        };
    }

    handleMessage(data) {
        switch (data.type) {
            case 'goal_set':
                console.log('Goal set:', data.goal);
                break;

            case 'dialogue':
                this.chatUI.addMessage(
                    data.robot_id,
                    data.robot_name,
                    data.robot_color,
                    data.text,
                    data.action
                );

                this.fleetUI.highlightSpeaker(data.robot_id);
                this.visualizer.highlightRobot(data.robot_id, true);

                document.getElementById('messageCount').textContent = this.chatUI.messageCount;

                // Trigger arm animations based on action type
                if (data.action) {
                    if (data.action.type === 'pick' && data.action.target) {
                        this.visualizer.animateArmPick(data.robot_id, data.action.target);
                    } else if (data.action.type === 'place') {
                        this.visualizer.animateArmPlace(data.robot_id);
                    }

                    if (data.action.target) {
                        this.visualizer.highlightZone(data.action.target, true);
                        setTimeout(() => this.visualizer.highlightZone(data.action.target, false), 1000);
                    }
                }
                break;

            case 'state':
                this.updateFromState(data.data);
                break;

            case 'complete':
                this.handleComplete(data);
                break;

            case 'reset':
                this.reset();
                break;
        }
    }

    updateFromState(state) {
        for (const [robotId, robot] of Object.entries(state.robots)) {
            this.fleetUI.updateRobot(robotId, robot.status, robot.held_item);
            this.visualizer.updateRobotPosition(robotId, robot.position);
        }

        for (const [itemId, item] of Object.entries(state.items)) {
            this.visualizer.updateItemPosition(itemId, item.position);
        }

        document.getElementById('roundCount').textContent = state.round;

        const shippingItems = state.zones?.shipping_zone?.items?.length || 0;
        document.getElementById('itemsMoved').textContent = shippingItems;
    }

    handleComplete(data) {
        const status = data.goal_completed ? 'Complete!' : 'Partial';
        this.updateMetrics(
            data.rounds,
            data.total_messages,
            document.getElementById('itemsMoved').textContent,
            status
        );

        for (const robotId of ['picker', 'packer', 'transport']) {
            this.visualizer.highlightRobot(robotId, false);
        }
        this.fleetUI.highlightSpeaker(null);

        this.isRunning = false;
        document.getElementById('startBtn').disabled = false;
        document.getElementById('startBtn').textContent = 'Start Swarm';
    }

    updateMetrics(rounds, messages, itemsMoved, status) {
        document.getElementById('roundCount').textContent = rounds;
        document.getElementById('messageCount').textContent = messages;
        document.getElementById('itemsMoved').textContent = itemsMoved;
        document.getElementById('goalStatus').textContent = status;
    }

    reset() {
        if (this.websocket && this.websocket.readyState === WebSocket.OPEN) {
            this.websocket.send(JSON.stringify({ action: 'reset' }));
            this.websocket.close();
        }

        this.chatUI.clear();
        this.fleetUI.reset();
        this.visualizer.reset();
        this.updateMetrics(0, 0, 0, 'Pending');

        this.isRunning = false;
        document.getElementById('startBtn').disabled = false;
        document.getElementById('startBtn').textContent = 'Start Swarm';
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    window.app = new SwarmMindApp();
});
