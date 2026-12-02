// The visitor's country, only to leave out videos YouTube does not play there (fight-videos.js). It comes from the
// device's time zone (no permission, no location, nothing sent anywhere); when the zone is not listed, from the
// region of the browser language (es-MX → MX). Unknown → null, and then no video is left out.
const ZONES = {
  ES: 'Europe/Madrid Atlantic/Canary Africa/Ceuta', AD: 'Europe/Andorra', PT: 'Europe/Lisbon Atlantic/Madeira Atlantic/Azores',
  FR: 'Europe/Paris', GB: 'Europe/London', IE: 'Europe/Dublin', IT: 'Europe/Rome', DE: 'Europe/Berlin', NL: 'Europe/Amsterdam',
  BE: 'Europe/Brussels', CH: 'Europe/Zurich', AT: 'Europe/Vienna', PL: 'Europe/Warsaw', SE: 'Europe/Stockholm', NO: 'Europe/Oslo',
  DK: 'Europe/Copenhagen', FI: 'Europe/Helsinki', CZ: 'Europe/Prague', RO: 'Europe/Bucharest', GR: 'Europe/Athens', UA: 'Europe/Kyiv Europe/Kiev',
  GE: 'Asia/Tbilisi', RU: 'Europe/Moscow Europe/Samara Europe/Volgograd Europe/Kaliningrad Asia/Yekaterinburg Asia/Omsk Asia/Novosibirsk Asia/Krasnoyarsk Asia/Irkutsk Asia/Yakutsk Asia/Vladivostok Asia/Magadan Asia/Kamchatka',
  KZ: 'Asia/Almaty Asia/Qostanay Asia/Aqtobe Asia/Aqtau Asia/Atyrau Asia/Oral', UZ: 'Asia/Tashkent Asia/Samarkand', KG: 'Asia/Bishkek', TJ: 'Asia/Dushanbe',
  AZ: 'Asia/Baku', AM: 'Asia/Yerevan', BY: 'Europe/Minsk', AE: 'Asia/Dubai', CN: 'Asia/Shanghai', JP: 'Asia/Tokyo', KR: 'Asia/Seoul',
  AU: 'Australia/Sydney Australia/Melbourne Australia/Brisbane Australia/Perth Australia/Adelaide Australia/Hobart Australia/Darwin', NZ: 'Pacific/Auckland',
  US: 'America/New_York America/Chicago America/Denver America/Los_Angeles America/Phoenix America/Anchorage Pacific/Honolulu America/Detroit America/Boise America/Indiana/Indianapolis America/Kentucky/Louisville',
  CA: 'America/Toronto America/Vancouver America/Edmonton America/Winnipeg America/Halifax America/St_Johns America/Regina America/Montreal',
  MX: 'America/Mexico_City America/Cancun America/Monterrey America/Tijuana America/Hermosillo America/Mazatlan America/Chihuahua America/Merida America/Bahia_Banderas America/Matamoros America/Ciudad_Juarez',
  AR: 'America/Argentina/Buenos_Aires America/Buenos_Aires America/Argentina/Cordoba America/Argentina/Mendoza America/Argentina/Salta America/Argentina/Tucuman America/Argentina/Jujuy America/Argentina/San_Luis America/Argentina/Ushuaia',
  CL: 'America/Santiago America/Punta_Arenas', CO: 'America/Bogota', PE: 'America/Lima', VE: 'America/Caracas', EC: 'America/Guayaquil',
  UY: 'America/Montevideo', PY: 'America/Asuncion', BO: 'America/La_Paz', CR: 'America/Costa_Rica', PA: 'America/Panama', GT: 'America/Guatemala',
  SV: 'America/El_Salvador', HN: 'America/Tegucigalpa', NI: 'America/Managua', DO: 'America/Santo_Domingo', PR: 'America/Puerto_Rico', CU: 'America/Havana',
  BR: 'America/Sao_Paulo America/Fortaleza America/Recife America/Bahia America/Manaus America/Belem America/Cuiaba America/Campo_Grande America/Porto_Velho America/Boa_Vista America/Rio_Branco America/Maceio America/Araguaina America/Noronha America/Santarem',
};
const BY_ZONE = new Map(Object.entries(ZONES).flatMap(([country, zones]) => zones.split(' ').map(zone => [zone, country])));

export function countryFrom({timeZone, languages = []} = {}) {
  if (BY_ZONE.has(timeZone)) return BY_ZONE.get(timeZone);
  for (const language of languages) {
    const region = /^[a-z]{2,3}-([A-Z]{2})$/i.exec(language || '')?.[1];
    if (region) return region.toUpperCase();
  }
  return null;
}
let cached;
export function visitorCountry() {
  if (cached === undefined) {
    try {
      cached = countryFrom({timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone, languages: globalThis.navigator?.languages || []});
    } catch { cached = null; }
  }
  return cached;
}
