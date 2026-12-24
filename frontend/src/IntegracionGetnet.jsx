import { useEffect, useState } from 'react'
import ComandosC2C from './ComandosC2C'
import MatrizEscenarios from './MatrizEscenarios'
import './ComandosC2C.css'

const API = '/api-pruebas/integracion-getnet'

const tarjeta = {
  padding: 20,
  border: '1px solid #e2e8f0',
  borderRadius: 12,
  background: '#f8fafc',
  textAlign: 'left',
}

const boton = {
  padding: '12px 18px',
  border: 0,
  borderRadius: 8,
  background: '#164e63',
  color: '#ffffff',
  fontWeight: 600,
}

const campo = {
  width: '100%',
  boxSizing: 'border-box',
  padding: 12,
  border: '1px solid #cbd5e1',
  borderRadius: 8,
  marginTop: 6,
  background: '#ffffff',
  color: '#1e293b',
}

const grilla = {
  display: 'grid',
  gridTemplateColumns:
    'repeat(auto-fit, minmax(220px, 1fr))',
  gap: 16,
}

const camposTerminal = [
  ['id_terminal', 'ID terminal'],
  ['id_sucursal', 'ID sucursal'],
  ['serial_number', 'Número de serie'],
]

const formularioVacio = {
  id_terminal: '',
  id_sucursal: '',
  serial_number: '',
  client_id: '',
  client_secret: '',
}

async function consultar(ruta, opciones = {}) {

  const respuesta = await fetch(`${API}${ruta}`, {
    cache: 'no-store',
    credentials: 'same-origin',
    ...opciones,
  })

  const datos = await respuesta.json().catch(
    () => null
  )

  if (!respuesta.ok) {
    throw new Error(
      typeof datos?.detail === 'string'
        ? datos.detail
        : `Error HTTP ${respuesta.status}`
    )
  }

  if (!datos || typeof datos !== 'object') {
    throw new Error('Respuesta del backend inválida.')
  }

  return datos
}

function validarPerfil(datos) {

  const booleanos = [
    'perfil_activo',
    'client_id_configurado',
    'client_secret_configurado',
    'url_uat_autorizada',
  ]

  if (
    datos.ambiente !== 'UAT' ||
    datos.origen !== (
      datos.perfil_activo ? 'SESION' : 'ENV'
    ) ||
    !booleanos.every(
      clave => typeof datos[clave] === 'boolean'
    ) ||
    !camposTerminal.every(
      ([clave]) => typeof datos[clave] === 'string'
    ) ||
    'client_id' in datos ||
    'client_secret' in datos ||
    'token' in datos
  ) {
    throw new Error('Respuesta de perfil inesperada.')
  }

  return datos
}

function Estado({ titulo, activo }) {

  return (
    <div style={tarjeta}>
      <div style={{ color: '#475569', fontSize: 14 }}>
        {titulo}
      </div>

      <strong style={{
        display: 'block',
        marginTop: 10,
        color: activo ? '#166534' : '#92400e',
      }}>
        {activo ? 'Correcto' : 'Pendiente'}
      </strong>
    </div>
  )
}

function ConfiguracionGetnet({ onBloqueo }) {

  const [perfil, setPerfil] = useState(null)
  const [configuracion, setConfiguracion] = useState(null)
  const [formulario, setFormulario] = useState(formularioVacio)

  const [editando, setEditando] = useState(false)
  const [conservar, setConservar] = useState(true)
  const [cargando, setCargando] = useState(true)
  const [guardando, setGuardando] = useState(false)
  const [probandoConexion, setProbandoConexion] = useState(false)
  const [resultadoConexion, setResultadoConexion] = useState(null)

  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [revision, setRevision] = useState(0)
  const [fecha, setFecha] = useState(null)

  useEffect(() => {

    const controlador = new AbortController()

    async function cargar() {

      setCargando(true)
      setPerfil(null)
      setConfiguracion(null)
      setFormulario(formularioVacio)
      setEditando(false)
      setError('')
      setMensaje('')

      try {

        const opciones = {
          signal: controlador.signal,
        }

        const [datos, config] = await Promise.all([
          consultar('/perfil', opciones),
          consultar('/configuracion', opciones),
        ])

        validarPerfil(datos)

        if (
          config.ambiente_objetivo !== 'UAT' ||
          typeof config.url_configurada !== 'boolean' ||
          config.url_uat_autorizada !==
            datos.url_uat_autorizada
        ) {
          throw new Error(
            'Configuración del ambiente inconsistente.'
          )
        }

        if (!controlador.signal.aborted) {
          setPerfil(datos)
          setConfiguracion(config)
          setFecha(new Date())
        }

      } catch (err) {

        if (!controlador.signal.aborted) {
          setError(err.message)
        }

      } finally {

        if (!controlador.signal.aborted) {
          setCargando(false)
        }
      }
    }

    cargar()

    return () => controlador.abort()

  }, [revision])

  function comenzarEdicion() {


    if (!perfil || cargando || guardando) {
      return
    }

    setFormulario({
      ...formularioVacio,
      id_terminal: perfil.id_terminal,
      id_sucursal: perfil.id_sucursal,
      serial_number: perfil.serial_number,
    })

    setConservar(
      perfil.client_id_configurado &&
      perfil.client_secret_configurado
    )

    setError('')
    setMensaje('')
    setResultadoConexion(null)
    setEditando(true)
  }

  function cancelarEdicion() {
    setFormulario(formularioVacio)
    setEditando(false)
    setError('')
  }

  function cambiarCampo(clave, valor) {

    setFormulario(anterior => ({
      ...anterior,
      [clave]: valor,
    }))
  }

  function cambiarCredenciales(mantener) {

    setConservar(mantener)

    setFormulario(anterior => ({
      ...anterior,
      client_id: '',
      client_secret: '',
    }))
  }

  async function guardar(evento) {

    evento.preventDefault()

    if (!perfil || guardando || !editando) return

    setError('')
    setMensaje('')
    setGuardando(true)

    try {

      const cuerpo = {
        id_terminal: formulario.id_terminal.trim(),
        id_sucursal: formulario.id_sucursal,
        serial_number: formulario.serial_number.trim(),
        conservar_credenciales: conservar,
        perfil_activo_esperado: perfil.perfil_activo,
      }

      if (!conservar) {

        cuerpo.client_id = formulario.client_id
        cuerpo.client_secret = formulario.client_secret
      }

      const datos = validarPerfil(
        await consultar('/perfil', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(cuerpo),
        })
      )

      if (!datos.perfil_activo) {
        throw new Error(
          'No se confirmó el guardado del perfil.'
        )
      }

      setPerfil(datos)
      setFecha(new Date())

      setMensaje(
        'Configuración temporal guardada correctamente. ' +
        'No se modificó la configuración global.'
      )

    } catch (err) {

      setError(
        err.message +
        ' Actualiza la configuración antes de continuar.'
      )

      setPerfil(null)

    } finally {

      setFormulario(formularioVacio)
      setEditando(false)
      setGuardando(false)
    }
  }

  async function probarConexion(evento) {

    evento.preventDefault()

    if (
      ocupado ||
      editando ||
      !perfil?.perfil_activo ||
      !perfil?.url_uat_autorizada
    ) return

    setProbandoConexion(true)
    setResultadoConexion(null)
    setError('')
    setMensaje('')

    try {

      const datos = await consultar(
        '/conexion/verificar',
        { method: 'POST' }
      )

      if (![
        'CONECTADO',
        'NO_CONECTADO',
        'INDETERMINADO'
      ].includes(datos?.estado)) {
        throw new Error('Respuesta no valida')
      }

      setResultadoConexion(datos)

    } catch {

      setResultadoConexion({
        estado: 'INDETERMINADO',
        response_message:
          'No fue posible confirmar la conexion. ' +
          'Revisa el perfil y su vigencia. ' +
          'No se realizaron reintentos automaticos.',
        fecha: new Date().toISOString(),
      })

    } finally {

      setProbandoConexion(false)

    }
  }

  const ocupado = cargando || guardando || probandoConexion

  useEffect(() => {
    onBloqueo?.(ocupado || editando)
    return () => onBloqueo?.(false)
  }, [ocupado, editando, onBloqueo])

  return (
    <>

      <section
        className="panel"
        style={{ textAlign: 'left' }}
      >

        <div className="panel-titulo">
          <h2>RF01 - Configuración y conexión UAT</h2>
        </div>

        <button
          type="button"
          style={boton}
          disabled={ocupado || editando}
          onClick={() => {
            setResultadoConexion(null)
            setRevision(n => n + 1)
          }}
        >
          Actualizar configuración
        </button>

        {cargando && (
          <p role="status">Consultando configuración...</p>
        )}

        {error && (
          <p role="alert" style={{ color: '#b42318' }}>
            {error}
          </p>
        )}

        {mensaje && (
          <p role="status" style={{
            padding: 14,
            background: '#dcfce7',
            color: '#166534',
            borderRadius: 8,
          }}>
            {mensaje}
          </p>
        )}

        {perfil && configuracion && (
          <>

            <h3>Estado del ambiente UAT</h3>

            <div style={grilla}>

              <Estado
                titulo="URL del servicio configurada"
                activo={configuracion.url_configurada}
              />

              <Estado
                titulo="Ambiente UAT autorizado"
                activo={perfil.url_uat_autorizada}
              />

              <Estado
                titulo="Credenciales configuradas"
                activo={
                  perfil.client_id_configurado &&
                  perfil.client_secret_configurado
                }
              />

              <Estado
                titulo="Terminal configurado"
                activo={camposTerminal.every(
                  ([clave]) => perfil[clave].trim()
                )}
              />

            </div>

            <form
              onSubmit={guardar}
              autoComplete="off"
              style={{ marginTop: 24 }}
            >

              <div style={tarjeta}>

                <h3>Configuración del terminal</h3>

                <div style={grilla}>

                  {camposTerminal.map(([clave, titulo]) => (

                    <label key={clave}>

                      {titulo}

                      <input
                        type="text"
                        style={campo}
                        value={
                          editando
                            ? formulario[clave]
                            : perfil[clave]
                        }
                        readOnly={!editando}
                        disabled={guardando}
                        required
                        maxLength={
                          clave === 'id_sucursal'
                            ? 20 : 150
                        }
                        pattern={
                          clave === 'id_sucursal'
                            ? '[0-9]+'
                            : undefined
                        }
                        onChange={e => cambiarCampo(
                          clave, e.target.value
                        )}
                      />

                    </label>
                  ))}

                </div>

              </div>

              <div style={{
                ...tarjeta,
                marginTop: 16,
              }}>

                <h3>Credenciales de integración</h3>

                {editando && (
                  <fieldset
                    disabled={guardando}
                    style={{
                      border: 0,
                      padding: 0,
                      marginBottom: 16,
                    }}
                  >

                    <legend>Modo de configuración</legend>

                    <label style={{ display: 'block' }}>

                      <input
                        type="radio"
                        name="credenciales"
                        checked={conservar}
                        disabled={
                          !perfil.client_id_configurado ||
                          !perfil.client_secret_configurado
                        }
                        onChange={() =>
                          cambiarCredenciales(true)
                        }
                      />

                      {' '}Conservar credenciales actuales

                    </label>

                    <label style={{ display: 'block' }}>

                      <input
                        type="radio"
                        name="credenciales"
                        checked={!conservar}
                        onChange={() =>
                          cambiarCredenciales(false)
                        }
                      />

                      {' '}Ingresar nuevas credenciales

                    </label>

                  </fieldset>
                )}

                <div style={grilla}>

                  <label>

                    Client ID

                    <input
                      type="text"
                      style={campo}
                      value={formulario.client_id}
                      placeholder={
                        editando && !conservar
                          ? 'Ingresar nuevo Client ID'
                          : perfil.client_id_configurado
                            ? 'Credencial configurada'
                            : 'No configurado'
                      }
                      disabled={
                        !editando || conservar || guardando
                      }
                      required={editando && !conservar}
                      maxLength={512}
                      autoComplete="off"
                      onChange={e => cambiarCampo(
                        'client_id', e.target.value
                      )}
                    />

                  </label>

                  <label>

                    Client Secret

                    <input
                      type="password"
                      style={campo}
                      value={formulario.client_secret}
                      placeholder={
                        editando && !conservar
                          ? 'Ingresar nuevo Client Secret'
                          : perfil.client_secret_configurado
                            ? '••••••••••••••••'
                            : 'No configurado'
                      }
                      disabled={
                        !editando || conservar || guardando
                      }
                      required={editando && !conservar}
                      maxLength={4096}
                      autoComplete="new-password"
                      onChange={e => cambiarCampo(
                        'client_secret', e.target.value
                      )}
                    />

                  </label>

                </div>

                <p style={{ color: '#64748b', fontSize: 13 }}>
                  Las credenciales almacenadas no se
                  devuelven al navegador.
                </p>

              </div>

              <div style={{
                ...tarjeta,
                marginTop: 16,
              }}>

                <h3>Perfil de configuración</h3>

                <p>
                  <strong>Origen: </strong>

                  {perfil.perfil_activo
                    ? 'Perfil temporal de sesión'
                    : 'Configuración inicial (.env)'}
                </p>

                <p>
                  <strong>Ambiente: </strong>UAT
                </p>

                <p>
                  <strong>URL base: </strong>
                  Administrada por el backend.
                </p>

                <p>
                  Los perfiles temporales tienen una
                  vigencia de 30 minutos desde su guardado.
                </p>

                <div style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  gap: 12,
                }}>

                  {!editando ? (

                    <button
                      type="button"
                      style={boton}
                      disabled={ocupado}
                      onClick={(evento) => {
  evento.preventDefault()
  comenzarEdicion()
}}
                    >
                      Editar configuración
                    </button>

                  ) : (

                    <>

                      <button
                        type="submit"
                        disabled={ocupado}
                        style={{
                          ...boton,
                          background: '#167d6a',
                        }}
                      >
                        {guardando
                          ? 'Guardando...'
                          : 'Guardar configuración temporal'}
                      </button>

                      <button
                        type="button"
                        style={{
                          ...boton,
                          background: '#64748b',
                        }}
                        disabled={ocupado}
                        onClick={cancelarEdicion}
                      >
                        Cancelar
                      </button>

                    </>
                  )}

                </div>

              </div>

            </form>

            <div style={{
              ...tarjeta,
              marginTop: 16,
            }}>

              <h3>Verificación de conexión POS</h3>

              <p>
                Comprueba la conectividad del terminal físico
                mediante el perfil temporal Getnet UAT.
              </p>

              <p>
                <strong>Comando C2C:</strong> 106 - POLL
              </p>

              {!perfil.perfil_activo && (
                <p style={{ color: '#92400e' }}>
                  Guarda un perfil temporal para realizar
                  la prueba de conexión.
                </p>
              )}

              {!perfil.url_uat_autorizada && (
                <p style={{ color: '#b91c1c' }}>
                  Ambiente UAT no autorizado.
                </p>
              )}

              <button
                type="button"
                disabled={
                  ocupado ||
                  editando ||
                  !perfil.perfil_activo ||
                  !perfil.url_uat_autorizada
                }
                onClick={probarConexion}
                style={{
                  ...boton,
                  background:
                    ocupado ||
                    editando ||
                    !perfil.perfil_activo ||
                    !perfil.url_uat_autorizada
                      ? '#94a3b8'
                      : '#167d6a',
                }}
              >
                {probandoConexion
                  ? 'Verificando conexión...'
                  : 'Probar conexión con POS'}
              </button>

              {probandoConexion && (
                <p role="status" style={{ color: '#475569' }}>
                  Verificando autenticación y conectividad
                  con el terminal Getnet UAT.
                  No repitas la solicitud.
                </p>
              )}

              {resultadoConexion && (
                <div
                  aria-live="polite"
                  style={{
                    marginTop: 16,
                    padding: 16,
                    borderRadius: 10,
                    background:
                      resultadoConexion.estado === 'CONECTADO'
                        ? '#dcfce7'
                        : resultadoConexion.estado === 'NO_CONECTADO'
                          ? '#fee2e2'
                          : '#fef3c7',
                    color:
                      resultadoConexion.estado === 'CONECTADO'
                        ? '#166534'
                        : resultadoConexion.estado === 'NO_CONECTADO'
                          ? '#991b1b'
                          : '#92400e',
                  }}
                >
                  <h4>
                    {resultadoConexion.estado === 'CONECTADO'
                      ? 'POS conectado correctamente'
                      : resultadoConexion.estado === 'NO_CONECTADO'
                        ? 'POS no conectado'
                        : 'Resultado indeterminado'}
                  </h4>

                  <p>{resultadoConexion.response_message}</p>

                  <p>
                    <strong>Código de respuesta:</strong>{' '}
                    {resultadoConexion.response_code ?? 'No disponible'}
                  </p>

                  <p>
                    <strong>ID de operación:</strong>{' '}
                    {resultadoConexion.id_pos_txs ?? 'No disponible'}
                  </p>

                  <p>
                    <strong>Fecha:</strong>{' '}
                    {resultadoConexion.fecha
                      ? new Date(
                          resultadoConexion.fecha
                        ).toLocaleString('es-CL', {
                          timeZone: 'America/Santiago',
                        })
                      : 'No disponible'}
                  </p>

                </div>
              )}

              <p style={{
                fontSize: 13,
                color: '#64748b',
              }}>
                Esta operación no genera ventas, cobros
                ni movimientos de inventario.
              </p>
            </div>

          </>
        )}

        {fecha && (
          <p style={{ color: '#64748b', fontSize: 13 }}>
            Última consulta o actualización confirmada: {
              fecha.toLocaleString('es-CL', {
                timeZone: 'America/Santiago',
              })
            }
          </p>
        )}

      </section>

    </>
  )
}

const seccionesC2C = [
  ['configuracion', 'Configuración y conexión'],
  ['comandos', 'Comandos C2C'],
  ['matriz', 'Matriz de escenarios'],
]

export default function IntegracionGetnet() {
  const [seccion, setSeccion] = useState('configuracion')
  const [bloqueado, setBloqueado] = useState(false)

  return (
    <>
      <div className="bienvenida">
        <div>
          <h2>Integración Getnet C2C</h2>

          <p>
            Plataforma interna de apoyo a la validación
            técnica de integraciones en ambiente UAT.
          </p>
        </div>

        <span className="etiqueta-demo">
          AMBIENTE DE PRUEBAS
        </span>
      </div>
      <nav className="c2c-secciones" aria-label="Secciones de integración">
        {seccionesC2C.map(([id, titulo]) => (
          <button
            type="button"
            key={id}
            aria-pressed={seccion === id}
            disabled={bloqueado && seccion !== id}
            onClick={() => setSeccion(id)}
          >
            {titulo}
          </button>
        ))}
      </nav>

      {seccion === 'configuracion' && (
        <ConfiguracionGetnet onBloqueo={setBloqueado} />
      )}
      {seccion === 'comandos' && (
        <div className="c2c-en-smartpos">
          <ComandosC2C onBloqueo={setBloqueado} />
        </div>
      )}
      {seccion === 'matriz' && <MatrizEscenarios />}
    </>
  )
}
