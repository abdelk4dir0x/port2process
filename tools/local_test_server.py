"""Benign local sockets for verifying port2process by hand. No malware.

Creates: a TCP listener, an established TCP connection, a TIME_WAIT-style
client connection, and a UDP listener. Prints the ports so you can find them
in port2process. Press Ctrl+C to stop.
"""
import socket
import threading
import time


def main() -> None:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    tcp_port = listener.getsockname()[1]

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp_port = udp.getsockname()[1]

    print(f"TCP listening port : {tcp_port}")
    print(f"UDP listening port : {udp_port}")
    print("Open port2process and look for these ports owned by python.exe.")
    print("Press Ctrl+C to stop.\n")

    clients: list[socket.socket] = []

    def accept_loop() -> None:
        while True:
            try:
                conn, _ = listener.accept()
                clients.append(conn)
                threading.Thread(target=serve, args=(conn,), daemon=True).start()
            except OSError:
                break

    def serve(conn: socket.socket) -> None:
        try:
            conn.recv(128)
            conn.sendall(b"ok")
        except OSError:
            pass

    threading.Thread(target=accept_loop, daemon=True).start()

    try:
        counter = 0
        while True:
            time.sleep(1.0)
            if counter % 3 == 0:
                client = socket.create_connection(("127.0.0.1", tcp_port), timeout=2)
                client.sendall(b"ping")
                client.recv(16)
                client.close()
            counter += 1
    except KeyboardInterrupt:
        print("\nStopping local test sockets…")
    finally:
        for client in clients:
            client.close()
        listener.close()
        udp.close()


if __name__ == "__main__":
    main()
