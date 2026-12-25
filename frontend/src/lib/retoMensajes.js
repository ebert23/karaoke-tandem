// Mensajes divertidos que aparecen antes de revelar un reto. Lista abierta —
// agregar más strings acá alcanza, no hace falta tocar nada más.
const MENSAJES = [
  // Épicos
  "¡ATENCIÓN, ATENCIÓN! 🎤 ¡Es hora del RETO! Prepárate, valiente…",
  "¡EL KARAOKE SE PONE SERIO! 🔥 ¡Hora del Reto!",
  "¡LUZ, CÁMARA… RETO! 📸 El público exige espectáculo.",
  // Con humor
  "¡SORPRESA! 😂 El karaoke decidió que ya estabas muy cómodo…",
  "¡MOMENTO VIRAL ACTIVADO! 📱 Hora del Reto. Si lo cumples, te hacemos famoso.",
  "¡PELIGRO! 😈 El reto ha elegido a su próxima víctima…",
  // Cortos
  "¡HORA DEL RETO! 🎲 ¡A darle con todo!",
  "¡RETO ACTIVADO! 🔥 ¿Aceptas el desafío?",
  "¡QUE EMPIECE EL SHOW! 🎭 Reto en 3… 2… 1…",
  // Más
  "¡CÓDIGO ROJO! 🚨 El micrófono acaba de elegir a su siguiente víctima…",
  "¡SE ACABÓ LA TREGUA! ⚡ Hora del Reto — nadie se salva.",
  "¡EL DESTINO HA HABLADO! 🔮 Y dice que te toca sufrir un poquito…",
  "¡ALERTA DE VERGÜENZA! 🙈 Prepará la sonrisa, viene el Reto.",
  "¡BASTA DE CANTAR TRANQUILO! 🎉 Es hora de complicarte la noche.",
];

// Los picantes van aparte para que el modo familiar no los muestre.
const PICANTES = [
  "¡AVISO PICANTE! 🌶️ Hora del Reto… que no te tiemblen las piernas.",
  "¡MODO SIN VERGÜENZA ACTIVADO! 😏 ¡Sin censura!",
];

export function mensajeAleatorio(familiar = false) {
  const lista = familiar ? MENSAJES : [...MENSAJES, ...PICANTES];
  return lista[Math.floor(Math.random() * lista.length)];
}
