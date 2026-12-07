# mytftp - Python TFTP Client

네트워크프로그래밍 기말과제 · 김경한 (2089006), 배재대학교 정보통신공학과

RFC 1350 기반 TFTP 클라이언트입니다. Python 소켓 API로 파일 다운로드(get)와 업로드(put)를 구현했습니다.

## 실행 환경
- Python 3
- 표준 라이브러리만 사용 (socket, argparse, struct, sys)

## 사용법
```
$ python3 mytftp.py host [-p port] <get|put> filename
```
| 인자 | 설명 |
|---|---|
| host | 서버 IP 주소 또는 도메인네임 |
| -p port | 서버 포트 (기본값 19001) |
| get / put | 다운로드 / 업로드 |
| filename | 전송할 파일 이름 |

## 예시
```
$ python3 mytftp.py 203.250.133.88 -p 69 put test.txt
$ python3 mytftp.py 203.250.133.88 -p 69 get test.txt
$ python3 mytftp.py localhost -p 69 get test.txt
```

## 구현 기능
- get(RRQ) / put(WRQ) 파일 전송, 512바이트 블록 단위 DATA/ACK 교환
- 도메인네임 또는 IP 주소로 호스트 지정 (찾을 수 없는 호스트는 오류 출력)
- `-p` 옵션으로 서버 포트 지정
- 1초 타임아웃, 최대 5회 재전송 후 "No response from server" 오류 종료
- 전송 중 DATA/ACK 유실 시 마지막 메시지 재전송
- 서버가 새로 연 포트(TID)로 이후 통신
- File not found, File already exists 등 ERROR 메시지 출력

## 실행 결과
```
$ python3 mytftp.py 203.250.133.88 -p 69 get nofile.txt
=> RRQ message: b'\x00\x01nofile.txt\x00netascii\x00'
Error: File not found.

$ python3 mytftp.py 203.250.133.88 -p 12345 get test.txt
=> RRQ message: b'\x00\x01test.txt\x00netascii\x00'
timeout, retransmit (1)
...
timeout, retransmit (5)
Error: No response from server after 5 tries.
```
