// Usa o app.json. Acrescenta: plugin expo-iap e o entitlement de compra externa no Brasil (iOS 26.5, acordo Apple/CADE).
// Só na exportação da versão web do site (EXPO_WEB_BASE=/api/web) define o caminho base.
module.exports = ({ config }) => {
  const c = {
    ...config,
    plugins: [...(config.plugins || []), "expo-iap"],
    ios: {
      ...(config.ios || {}),
      entitlements: { ...((config.ios || {}).entitlements || {}), "com.apple.developer.storekit.custom-purchase-link.allowed-regions": ["br"] },
    },
  };
  return process.env.EXPO_WEB_BASE ? { ...c, experiments: { ...(c.experiments || {}), baseUrl: process.env.EXPO_WEB_BASE } } : c;
};
