# 정보를 엄청 빠르게 찾아주는 작은 저장소 만들기

## 1. 프로젝트 소개

이 프로젝트는 Python으로 Redis의 핵심 기능을 간단히 재현한 CLI 기반 인메모리
Key-Value 저장소입니다. 내장 딕셔너리나 집합으로 저장소를 대체하지 않고,
해시맵·이중 연결 리스트·최소 힙을 직접 구현해 데이터 조회와 LRU/TTL 관리에
활용했습니다.

## 2. 개발 환경 및 실행 방법

- Python 3.8 이상
- 외부 라이브러리 없이 Python 표준 라이브러리 사용

프로젝트 디렉터리(`B5-1`)에서 다음 명령으로 실행합니다.

```bash
python3 -m mini_redis
```

`exit` 또는 `quit`을 입력하면 종료합니다. 키와 값은 큰따옴표로 감싸 공백을
포함할 수 있습니다.

## 3. 구현 기능

#### String 명령어

| 명령어 | 기능 |
| --- | --- |
| `SET key value` | 문자열 값을 저장합니다. 기존 키를 덮어쓰면 TTL을 초기화합니다. |
| `GET key` | 값을 조회합니다. 조회에 성공하면 해당 키를 LRU 최신 위치로 이동합니다. |
| `DEL key` | 키를 삭제하고 삭제 개수를 반환합니다. |
| `EXISTS key` | 키의 존재 여부를 반환합니다. |
| `DBSIZE` | 현재 저장된 키 개수를 반환합니다. |
| `KEYS` | 저장된 전체 키를 출력합니다. |

#### 메모리 관리 명령어

| 명령어 | 기능 |
| --- | --- |
| `CONFIG SET maxmemory bytes` | 최대 메모리를 바이트 단위로 설정합니다. `0`은 제한 없음입니다. |
| `INFO memory` | 메모리 사용량, 제한, 누적 제거 키 수를 출력합니다. |

메모리 사용량은 `UTF-8 키 바이트 수 + UTF-8 값 바이트 수`의 합으로 계산합니다.
제한을 초과하면 가장 오래 사용되지 않은 키부터 제거합니다. 키와 값의 합이
제한 자체보다 큰 `SET`은 OOM 오류를 반환하고 저장하지 않습니다.

#### TTL 명령어

| 명령어 | 기능 |
| --- | --- |
| `EXPIRE key seconds` | 키에 초 단위 만료 시간을 설정합니다. 0 이하이면 즉시 삭제합니다. |
| `TTL key` | 남은 만료 시간, 미설정(`-1`), 또는 없는 키(`-2`)를 반환합니다. |

만료된 키는 다음 명령 처리 시 확인하여 삭제합니다. TTL 만료 시간은 최소 힙으로
관리하며, 키 삭제·갱신 후 남은 오래된 힙 항목은 실제 만료 시 현재 만료 시각과
비교해 무시합니다.

## 4. 자료구조 구현

- **이중 연결 리스트** (`mini_redis/linked_list.py`): `prev`, `next`, `data`를 가진
  노드와 앞/뒤 삽입·삭제, 노드 삭제, 맨 앞으로 이동 연산을 구현했습니다.
  해시맵의 체이닝 버킷 및 LRU 순서 관리에 사용합니다.
- **체이닝 해시맵** (`mini_redis/hash_map.py`): 직접 설계한 문자열 해시 함수와
  연결 리스트 버킷으로 충돌을 처리합니다. 로드 팩터가 0.75를 초과하면 버킷을
  두 배로 확장합니다.
- **최소 힙** (`mini_redis/min_heap.py`): 배열 기반 이진 최소 힙입니다.
  `_heapify_up`, `_heapify_down`으로 삽입과 삭제 후 힙 속성을 유지하며,
  `(만료 시각, 키)` 항목의 가장 빠른 만료를 확인합니다.
- **캐시 및 명령 처리** (`mini_redis/store.py`): 명령 실행, LRU 갱신 및 제거,
  TTL 검사, 메모리 사용량 관리를 담당합니다.

LRU 조회·이동은 해시맵에서 해당 리스트 노드를 찾고 연결 리스트에서 그 노드를
앞으로 옮겨 평균 O(1)에 처리합니다. 가장 오래된 키는 리스트의 마지막에서
가져와 제거합니다.

## 5. 실행 예시

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> GET user:1
"Alice"
mini-redis> EXPIRE user:2 5
(integer) 1
mini-redis> TTL user:2
(integer) 4
mini-redis> INFO memory
used_memory:20
maxmemory:30
evicted_keys:0
mini-redis> quit
```

## 6. 테스트

단위 테스트는 자료구조 동작, 명령 인자 및 오류 처리, UTF-8 메모리 계산, LRU
제거, OOM, TTL 갱신 및 오래된 힙 항목 처리를 확인합니다.

```bash
python3 -m unittest discover -v
```

## 7. 디렉터리 구조

```text
B5-1/
├── mini_redis/              # 실행 프로그램과 핵심 자료구조 모듈
│   ├── __init__.py
│   ├── __main__.py          # python3 -m mini_redis 진입점
│   ├── cli.py               # REPL 입력과 출력
│   ├── hash_map.py          # 체이닝 해시맵
│   ├── linked_list.py       # 이중 연결 리스트
│   ├── min_heap.py          # 최소 힙
│   └── store.py             # 명령, LRU, TTL, 메모리 관리
├── tests/                   # 자동 테스트 코드
│   ├── __init__.py
│   └── test_mini_redis.py
├── .gitignore
└── README.md
```

`mini_redis`는 프로그램의 구현 코드가 들어 있는 Python 패키지이고, `tests`는
프로그램이 요구대로 동작하는지 자동으로 확인하는 테스트 코드 디렉터리입니다.
