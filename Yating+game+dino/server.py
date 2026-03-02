import http.server
import ssl

server_address = ('0.0.0.0', 8083)
httpd = http.server.HTTPServer(server_address, http.server.SimpleHTTPRequestHandler)

# 載入剛才產生的憑證
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(certfile='./server.crt', keyfile='./server.key')

httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)

print("Windows HTTPS 伺服器已啟動: https://localhost:8083")
print("若要用手機連線，請查詢本機 IP (cmd 輸入 ipconfig)")
httpd.serve_forever()