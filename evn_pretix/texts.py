"""
What ElectrifyingTheUS's requests put in front of people, in English and Spanish: the invitation an organizer gets,
and the first ticket of a new event.
"""

TEXTS = {
    "ticket.free": {"en": "Free registration", "es": "Registro gratuito"},
    "invite.subject": {
        "en": "Set up registration for your events on ElectrifyingTheUS",
        "es": "Active el registro de sus eventos en ElectrifyingTheUS",
    },
    "invite.body": {
        "en": "Hello {name},\n\n"
              "ElectrifyingTheUS has set up registration and tickets for {organization}. People who find your "
              "events on ElectrifyingTheUS can then sign up right there, and you get reminder emails and a "
              "check-in list for the door.\n\n"
              "1. Open this link to create your account. It works once:\n{url}\n\n"
              "2. Choose a password and set up two-step sign-in with an app on your phone. This keeps your "
              "registrants' details safe.\n\n"
              "3. Add your tickets or free registration, and press \"Go live\" when it is ready.\n\n"
              "You can invite your own team from the same pages.\n\n"
              "Questions? Just reply to this email.\n\n"
              "The ElectrifyingTheUS team",
        "es": "Hola, {name}:\n\n"
              "ElectrifyingTheUS activó el registro y los boletos para {organization}. Las personas que encuentren "
              "sus eventos en ElectrifyingTheUS podrán inscribirse allí mismo, y usted tendrá correos de "
              "recordatorio y una lista para la entrada.\n\n"
              "1. Abra este enlace para crear su cuenta. Funciona una sola vez:\n{url}\n\n"
              "2. Elija una contraseña y active el inicio de sesión en dos pasos con una aplicación en su teléfono. "
              "Así se protegen los datos de las personas que se registran.\n\n"
              "3. Agregue sus boletos o el registro gratuito, y pulse \"Iniciar venta\" cuando esté listo.\n\n"
              "Desde las mismas páginas puede invitar a su equipo.\n\n"
              "¿Preguntas? Responda a este correo.\n\n"
              "El equipo de ElectrifyingTheUS",
    },
}
