DROP TABLE IF EXISTS ordenes;
DROP TABLE IF EXISTS presupuestos;
DROP TABLE IF EXISTS cctv_instalaciones;
DROP TABLE IF EXISTS cctv_camaras;
DROP TABLE IF EXISTS clientes;
DROP TABLE IF EXISTS movimientos;
DROP TABLE IF EXISTS repuestos;
DROP TABLE IF EXISTS repuestos_items;
DROP TABLE IF EXISTS orden_repuestos;
DROP TABLE IF EXISTS usuarios;
DROP TABLE IF EXISTS configuracion;
DROP TABLE IF EXISTS caja_sesiones;
DROP TABLE IF EXISTS caja_movimientos;

CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    telefono TEXT,
    usuario TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    cargo TEXT NOT NULL -- Administrador, Operador, Técnico
);

CREATE TABLE configuracion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clave TEXT UNIQUE NOT NULL,
    valor TEXT
);

CREATE TABLE clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    telefono TEXT,
    localidad TEXT,
    direccion TEXT
);

CREATE TABLE ordenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER,
    numero_orden TEXT UNIQUE,
    cliente TEXT NOT NULL,
    contacto TEXT,
    tipo_equipo TEXT,
    marca TEXT,
    modelo TEXT,
    numero_serie TEXT,
    observaciones_accesorios TEXT,
    falla_declarada TEXT,
    reparacion_efectuada TEXT,
    repuestos_utilizados TEXT,
    tecnico_asignado TEXT,
    total REAL DEFAULT 0,
    monto_abonado REAL DEFAULT 0,
    estado_pago TEXT, -- 'Debe', 'Pagado', 'En Cuenta Corriente'
    fecha_ingreso TEXT NOT NULL,
    estado TEXT,
    imagen_ingreso1 TEXT,
    imagen_ingreso2 TEXT,
    imagen_final1 TEXT,
    imagen_final2 TEXT,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE SET NULL
);

CREATE TABLE presupuestos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER,
    numero_presupuesto TEXT UNIQUE, cliente_nombre TEXT, cliente_direccion TEXT, cliente_localidad TEXT,
    cliente_telefono TEXT, cliente_dni TEXT, seguro_empresa TEXT, seguro_afiliado TEXT, siniestro_fecha TEXT,
    siniestro_equipo TEXT, siniestro_modelo TEXT, siniestro_serie TEXT, descripcion_siniestro TEXT,
    revision_falla TEXT, solucion_propuesta TEXT, monto_presupuesto REAL, fecha_creacion TEXT,
    imagen_ingreso1 TEXT, imagen_ingreso2 TEXT, imagen_final1 TEXT, imagen_final2 TEXT,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE SET NULL
);

CREATE TABLE cctv_instalaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL,
    direccion_instalacion TEXT,
    lugar_instalacion TEXT,
    fecha_instalacion TEXT,
    dvr_marca TEXT,
    dvr_modelo TEXT,
    dvr_usuario TEXT,
    dvr_password TEXT,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE CASCADE
);

CREATE TABLE cctv_camaras (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instalacion_id INTEGER NOT NULL,
    marca TEXT,
    modelo TEXT,
    numero_serie TEXT,
    password TEXT,
    FOREIGN KEY (instalacion_id) REFERENCES cctv_instalaciones (id) ON DELETE CASCADE
);

CREATE TABLE movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    monto_presupuestado REAL,
    aceptado_cliente INTEGER DEFAULT 0,
    fecha_aceptacion TEXT,
    FOREIGN KEY (orden_id) REFERENCES ordenes (id) ON DELETE CASCADE
);

CREATE TABLE repuestos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT UNIQUE NOT NULL,
    nombre TEXT NOT NULL,
    marca TEXT,
    modelo TEXT,
    proveedor TEXT,
    fecha_compra TEXT,
    garantia_dias INTEGER DEFAULT 0,
    stock_actual INTEGER DEFAULT 0
);

CREATE TABLE repuestos_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repuesto_id INTEGER NOT NULL,
    numero_serie TEXT UNIQUE NOT NULL,
    estado TEXT DEFAULT 'disponible',
    orden_id_uso INTEGER,
    FOREIGN KEY (repuesto_id) REFERENCES repuestos (id) ON DELETE CASCADE,
    FOREIGN KEY (orden_id_uso) REFERENCES ordenes (id) ON DELETE SET NULL
);

CREATE TABLE orden_repuestos (
    orden_id INTEGER NOT NULL,
    repuesto_item_id INTEGER NOT NULL,
    PRIMARY KEY (orden_id, repuesto_item_id),
    FOREIGN KEY (orden_id) REFERENCES ordenes (id) ON DELETE CASCADE,
    FOREIGN KEY (repuesto_item_id) REFERENCES repuestos_items (id) ON DELETE CASCADE
);

CREATE TABLE caja_sesiones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL,
    usuario_nombre TEXT,
    fecha_apertura TEXT NOT NULL,
    monto_inicial REAL NOT NULL,
    fecha_cierre TEXT,
    monto_final_calculado REAL,
    monto_final_real REAL,
    diferencia REAL,
    estado TEXT NOT NULL, -- 'Abierta', 'Cerrada'
    FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
);

CREATE TABLE caja_movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sesion_id INTEGER NOT NULL,
    orden_id INTEGER,
    cliente_id INTEGER,
    fecha TEXT NOT NULL,
    tipo TEXT NOT NULL, -- 'Ingreso Orden', 'Egreso', 'Pago C/C'
    descripcion TEXT NOT NULL,
    monto REAL NOT NULL,
    medio_pago TEXT, -- 'Efectivo', 'MP', 'Transferencia', 'Cheque'
    comprobante_img TEXT,
    FOREIGN KEY (sesion_id) REFERENCES caja_sesiones (id) ON DELETE CASCADE,
    FOREIGN KEY (orden_id) REFERENCES ordenes (id) ON DELETE SET NULL,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE SET NULL
);