
import { send, clearAccessToken } from './api.js';

// Convertir los nombres de propiedades del backend (camelCase)
// a los nombres que esperan los componentes del frontend.
export const userApi = {
  // Obtener información de la cuenta.
  async getCuenta() {
    const data = await send('GET', '/usuarios/me');

    return {
      ...data,
      guardar_fotos: data.guardarFotos,
    };
  },

  // Actualizar la preferencia de guardar fotografías.
  saveFotos(valor) {
    return send('PATCH', '/usuarios/me', {
      guardarFotos: valor,
    });
  },

  // Obtener el perfil físico.
  async getPerfil() {
    const data = await send('GET', '/perfil');

    return {
      ...data,
      peso_kg: data.pesoKg,
      estatura_cm: data.estaturaCm,
      nivel_actividad: data.nivelActividad,
    };
  },

  // Guardar el perfil físico.
  savePerfil(perfil) {
    return send('PUT', '/perfil', {
      edad: perfil.edad,
      sexo: perfil.sexo,
      pesoKg: perfil.peso_kg,
      estaturaCm: perfil.estatura_cm,
      nivelActividad: perfil.nivel_actividad,
    });
  },

  // Obtener las actividades preferidas.
  async getPreferencias() {
    const data = await send(
      'GET',
      '/perfil/preferencias-actividad'
    );

    return {
      actividades: data.actividadIds || [],
    };
  },

  // Guardar las actividades preferidas.
  savePreferencias(ids) {
    return send(
      'PUT',
      '/perfil/preferencias-actividad',
      { actividadIds: ids }
    );
  },

  // Obtener los consentimientos aceptados.
  async getConsentimientos() {
    const data = await send('GET', '/consentimientos')

    return (data.aceptados || []).map((consentimiento) => ({
      ...consentimiento,
      aceptado_at: consentimiento.aceptadoAt,
    }))
  },


  // Eliminar todas las comidas y fotografías del historial.
  deleteHistorial() {
    return send(
      'DELETE',
      '/comidas',
      undefined,
      true,
      { 'X-Confirm': 'eliminar-historial' }
    );
  },

  // Eliminar la cuenta.
  async deleteCuenta(password) {
    try {
      return await send('DELETE', '/usuarios/me', { password })
    } finally {
      clearAccessToken()
    }
  },

  // Cerrar sesión.
  async logout() {
    try {
      return await send('POST', '/auth/logout');
    } finally {
      clearAccessToken();
    }
  },
};
