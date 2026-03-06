# One job of server is to respond to incoming messages from proxy and send them
# back out
import socket


def main():
    generalSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    generalSocket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    generalSocket.bind(("127.0.0.1", 7000)) #Attaching socket to IP and port number 7000
    generalSocket.listen()  # waiting for connections
    print("Listening on port 7000...")

    # We wish to always be accepting connections, so we add the while statement below
    while True:
        privateSocket, addr = generalSocket.accept() # "picking up the phone" / blocking
        with privateSocket:
            messageFromBytes = privateSocket.recv(1024).decode()
            print("----------------------------")
            print("Received from Proxy:")
            print("----------------------------")
            print(f'"{messageFromBytes}"')

            if messageFromBytes == "Ping":
                response = "Pong"
            elif messageFromBytes == "Pong":
                response = "Ping"
            else:
                response = messageFromBytes[::-1]  # printing data in reverse order to send back 

            print("----------------------------")
            print("Sent to Proxy:")
            print("----------------------------")
            print(f'"{response}"')

            privateSocket.sendall(response.encode())
        

# Python convention
if __name__ == "__main__":
    main()