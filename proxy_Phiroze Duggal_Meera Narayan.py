## proxy 3 steps: 
# 1. Listen for client.
# 2. Grab the data
# 3. if the server is on BlockList, produce "BlockList Error"
#    else forward message to server 

import socket
import json  # to parse the message of the client

portOfProxy = 8000
hostIP = "127.0.0.1"

blockList = {  # Random list...
    "192.168.0.50",
    "10.10.10.10",
    "172.20.0.3",
    "203.0.113.99",
    "198.51.100.1",
}

# Proxy acting like second client (as interpreted by server)
# code reimplimented from client.py since this is the same situation (client)
# but towards the server now
# **Socket to talk to server!**
def secondClient(ipOfServer, portOfServer, message):
    # 2nd socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as generalSocket:
        generalSocket.connect((ipOfServer, portOfServer))
        generalSocket.sendall(message.encode())
        serverHS = generalSocket.recv(1024).decode()  # handshake
    return serverHS

def main():
    # **Socket to talk to client!* -- stays open the whole time listening
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sockToClient:
        sockToClient.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sockToClient.bind((hostIP, portOfProxy))
        sockToClient.listen()
        print("Listening on port 8000...")

        while True:
            specifiedSocket, addr = sockToClient.accept()
            with specifiedSocket:
                bytesData = specifiedSocket.recv(4096).decode()
                stringData = json.loads(bytesData)

                server_ip   = stringData["server_ip"]
                server_port = stringData["server_port"]
                message     = stringData["message"]

                print("----------------------------")
                print("Received from Client:")
                print("----------------------------")
                print("data = {")
                print(f'"server_ip": "{server_ip}"')
                print(f'"server_port": {server_port}')
                print(f'"message": "{message}"')
                print("}")

                ## Catch statement if in blocklist
                if server_ip in blockList:
                    response = "Blocklist Error"
                    print(f"[Proxy] {server_ip} is blocklisted.")
                else:
                    print("----------------------------")
                    print("Sent to Server:")
                    print("----------------------------")
                    print(f'"{message}"')

                    response = secondClient(server_ip, server_port, message)

                    print("----------------------------")
                    print("Received from Server:")
                    print("----------------------------")
                    print(f'"{response}"')

                print("----------------------------")
                print("Sent to Client:")
                print("----------------------------")
                print(f'"{response}"')

                specifiedSocket.sendall(response.encode())

if __name__ == "__main__":
    main()