import socket
import sys
import json

hostValue = "127.0.0.1"
portOfProxyValue = 8000
ipOfServer = "10.10.10.10"
portOfServerValue = 7000

def main():
    # first argument is filename, second is first argument passed or the 
    # message sent
    message = sys.argv[1] 

    # JSON object
    sendingData = {
        "server_ip":   ipOfServer,
        "server_port": portOfServerValue,
        "message":     message,
    }

    print("----------------------------")
    print("Sent to Proxy:")
    print("----------------------------")
    print("data = {")
    print(f'"server_ip": "{sendingData["server_ip"]}"')
    print(f'"server_port": {sendingData["server_port"]}')
    print(f'"message": "{sendingData["message"]}"')
    print("}")

    # creating socket:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as privateSocket:
        privateSocket.connect((hostValue, portOfProxyValue))  #connecting to proxy + start of handshake
        privateSocket.sendall(json.dumps(sendingData).encode())  #sending data
        response = privateSocket.recv(1024).decode()  # reading response
    
    print("----------------------------")
    print("Received from Proxy:")
    print("----------------------------")
    print(f'"{response}"')


if __name__ == "__main__":
    main()