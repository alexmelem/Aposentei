// Usa o app.json como está. Só na exportação da versão web do site (EXPO_WEB_BASE=/api/web) define o caminho base.
module.exports = ({ config }) => (process.env.EXPO_WEB_BASE ? { ...config, experiments: { ...(config.experiments || {}), baseUrl: process.env.EXPO_WEB_BASE } } : config);
