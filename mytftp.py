#!/usr/bin/python3
# $ mytftp host [-p port_number] <get|put> filename

import socket
import argparse
from struct import pack
import sys

DEFAULT_PORT = 19001
BLOCK_SIZE = 512
DEFAULT_TRANSFER_MODE = 'netascii'
TIME_OUT = 1.0
MAX_TRY = 5

OPCODE = {'RRQ': 1, 'WRQ': 2, 'DATA': 3, 'ACK': 4, 'ERROR': 5}
MODE = {'netascii': 1, 'octet': 2, 'mail': 3}
ERROR_CODE = {
    0: "Not defined, see error message (if any).",
    1: "File not found.",
    2: "Access violation.",
    3: "Disk full or allocation exceeded.",
    4: "Illegal TFTP operation.",
    5: "Unknown transfer ID.",
    6: "File already exists.",
    7: "No such user."
}


##################################################
# 메시지 생성/전송 함수
##################################################
def send_rrq(sock, server_address, filename, mode):
    format = f'>h{len(filename)}sB{len(mode)}sB'
    rrq_message = pack(format, OPCODE['RRQ'], bytes(filename, 'utf-8'),
                       0, bytes(mode, 'utf-8'), 0)
    sock.sendto(rrq_message, server_address)
    print(f'=> RRQ message: {rrq_message}')
    return rrq_message


def send_wrq(sock, server_address, filename, mode):
    format = f'>h{len(filename)}sB{len(mode)}sB'
    wrq_message = pack(format, OPCODE['WRQ'], bytes(filename, 'utf-8'),
                       0, bytes(mode, 'utf-8'), 0)
    sock.sendto(wrq_message, server_address)
    print(f'=> WRQ message: {wrq_message}')
    return wrq_message


def send_ack(sock, server_address, seq_num):
    format = f'>hH'
    ack_message = pack(format, OPCODE['ACK'], seq_num)
    sock.sendto(ack_message, server_address)
    print(f'=> Block number: {seq_num}, Ack message: {ack_message}')
    return ack_message


def send_data(sock, server_address, seq_num, data):
    format = f'>hH{len(data)}s'
    data_message = pack(format, OPCODE['DATA'], seq_num, data)
    sock.sendto(data_message, server_address)
    print(f'=> Block number: {seq_num}, Data: {len(data)} bytes')
    return data_message


##################################################
# 메시지 수신 (타임아웃이면 마지막 메시지 재전송)
##################################################
def receive_message(sock, server_address, last_message):
    retry = 0
    while True:
        try:
            return sock.recvfrom(516)
        except socket.timeout:
            retry += 1
            if retry <= MAX_TRY:
                print(f'timeout, retransmit ({retry})')
                sock.sendto(last_message, server_address)
            else:
                print(f'Error: No response from server after {MAX_TRY} tries.')
                sys.exit(1)


##################################################
# 파일 다운로드
##################################################
def do_download(server_address, filename):

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(TIME_OUT)

    # 다운로드 세션 start
    last_message = send_rrq(sock, server_address, filename, DEFAULT_TRANSFER_MODE)
    file = open(filename, 'wb')
    expected_block_number = 1

    while True:
        # ACK는 서버가 새로 연 포트(server_address)로 보내야 함
        message, server_address = receive_message(sock, server_address, last_message)
        opcode = int.from_bytes(message[:2], 'big')

        if opcode == OPCODE['DATA']:
            block_number = int.from_bytes(message[2:4], 'big')
            if block_number == expected_block_number:
                last_message = send_ack(sock, server_address, block_number)
                expected_block_number = block_number + 1
                file_block = message[4:]
                file.write(file_block)
                if len(file_block) < BLOCK_SIZE:
                    print('Download complete')
                    break
            else:
                sock.sendto(last_message, server_address)   # 직전 ACK 재전송

        elif opcode == OPCODE['ERROR']:
            error_code = int.from_bytes(message[2:4], byteorder='big')
            print(f'Error: {ERROR_CODE[error_code]}')       # File not found 등
            break

        else:
            print(f'Error: unexpected message type: {opcode}')
            break

    file.close()
    sock.close()


##################################################
# 파일 업로드
##################################################
def do_upload(server_address, filename):

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(TIME_OUT)

    # INIT : WRQ 전송 후 ACK 0 수신
    last_message = send_wrq(sock, server_address, filename, DEFAULT_TRANSFER_MODE)
    message, server_address = receive_message(sock, server_address, last_message)
    opcode = int.from_bytes(message[:2], 'big')

    if opcode == OPCODE['ERROR']:
        error_code = int.from_bytes(message[2:4], byteorder='big')
        print(f'Error: {ERROR_CODE[error_code]}')           # File already exists 등
        sock.close()
        return

    file = open(filename, 'rb')
    block_number = 1

    while True:
        file_block = file.read(BLOCK_SIZE)
        last_message = send_data(sock, server_address, block_number, file_block)
        message, server_address = receive_message(sock, server_address, last_message)
        opcode = int.from_bytes(message[:2], 'big')

        if opcode == OPCODE['ACK']:
            if len(file_block) < BLOCK_SIZE:                # 마지막 블록
                print('Upload complete')
                break
            block_number += 1
            continue

        elif opcode == OPCODE['ERROR']:
            error_code = int.from_bytes(message[2:4], byteorder='big')
            print(f'Error: {ERROR_CODE[error_code]}')
            break

        else:
            print(f'Error: unexpected message type: {opcode}')
            break

    file.close()
    sock.close()


##################################################
# 메인 쓰레드
##################################################
if __name__ == "__main__":

    # parse command line arguments
    parser = argparse.ArgumentParser(description='TFTP client program')
    parser.add_argument(dest="host", help="Server IP address or domain name", type=str)
    parser.add_argument(dest="operation", help="get or put a file", type=str)
    parser.add_argument(dest="filename", help="name of file to transfer", type=str)
    parser.add_argument("-p", "--port", dest="port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

        # 도메인네임이면 IP 주소로 변환
    try:
        server_ip = socket.gethostbyname(args.host)
    except socket.gaierror:
        print(f'Error: unknown host {args.host}')
        sys.exit(1)
    server_address = (server_ip, args.port)

    if args.operation == 'get':
        do_download(server_address, args.filename)

    elif args.operation == 'put':
        do_upload(server_address, args.filename)

    else:
        print('Error: operation must be get or put')

    sys.exit(0)