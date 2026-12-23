// Same-origin API: works from phones on the LAN and avoids hardcoded hosts
export default {
	server: { proxy: { '/api/': 'http://127.0.0.1:5001' } }
};
