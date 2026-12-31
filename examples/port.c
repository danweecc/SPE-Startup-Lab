/* Blocking byte-stream example. No LAB2, modem controls or reconnects. */
#include "port.h"
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <winsock2.h>
#include <windows.h>
struct Port { int tcp; SOCKET sock; HANDLE com; };
#else
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
#include <termios.h>
#include <unistd.h>
struct Port { int tcp; int sock; int com; };
#define INVALID_SOCKET (-1)
#endif

void port_close(Port *p) {
    if (!p) return;
#ifdef _WIN32
    if (p->tcp) {
        if (p->sock != INVALID_SOCKET) closesocket(p->sock);
        WSACleanup();
    } else if (p->com != INVALID_HANDLE_VALUE) CloseHandle(p->com);
#else
    int fd = p->tcp ? p->sock : p->com;
    if (fd >= 0) close(fd);
#endif
    free(p);
}

static int open_serial(Port *p, const char *name, unsigned baud) {
#ifdef _WIN32
    char path[32];
    DCB cfg = {0};
    COMMTIMEOUTS t = {0, 0, 5000, 0, 5000};
    p->com = INVALID_HANDLE_VALUE;
    if (strncmp(name, "COM", 3) || !name[3] ||
        strspn(name+3, "0123456789") != strlen(name+3) || strlen(name)>16) return 0;
    snprintf(path, sizeof path, "\\\\.\\%s", name);
    p->com = CreateFileA(path, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                         OPEN_EXISTING, 0, NULL);
    if (p->com == INVALID_HANDLE_VALUE) return 0;
    cfg.DCBlength = sizeof cfg;
    cfg.BaudRate = baud;
    cfg.fBinary = TRUE;
    cfg.ByteSize = 8;
    cfg.Parity = NOPARITY;
    cfg.StopBits = ONESTOPBIT;
    return SetCommState(p->com, &cfg) && SetCommTimeouts(p->com, &t);
#else
    struct termios cfg;
    speed_t speed;
    p->com = -1;
    if (strncmp(name, "/dev/", 5)) return 0;
    switch (baud) {
        case 4800: speed = B4800; break;
        case 9600: speed = B9600; break;
        case 19200: speed = B19200; break;
        case 38400: speed = B38400; break;
        case 57600: speed = B57600; break;
        case 115200: speed = B115200; break;
        default: return 0;
    }
    p->com = open(name, O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (p->com < 0 || tcgetattr(p->com, &cfg)) return 0;
    cfg.c_iflag = cfg.c_oflag = cfg.c_lflag = 0;
    cfg.c_cflag = CS8 | CREAD | CLOCAL;
    cfg.c_cc[VMIN] = 1;
    cfg.c_cc[VTIME] = 0;
    return !cfsetispeed(&cfg, speed) && !cfsetospeed(&cfg, speed)
        && !tcsetattr(p->com, TCSANOW, &cfg);
#endif
}

Port *port_open(const char *device, unsigned baud) {
    const char prefix[] = "socket://127.0.0.1:";
    Port *p = calloc(1, sizeof *p);
    if (!p) return NULL;
    if (strncmp(device, prefix, sizeof prefix - 1)) {
        if (open_serial(p, device, baud)) return p;
        port_close(p);
        return NULL;
    }
    const char *digits = device + sizeof prefix - 1;
    unsigned long n = strtoul(digits, NULL, 10);
    if (!n || n > 65535 || strspn(digits, "0123456789") != strlen(digits)) {
        free(p);
        return NULL;
    }
#ifdef _WIN32
    WSADATA ws;
    if (WSAStartup(MAKEWORD(2,2), &ws)) { free(p); return NULL; }
#endif
    p->tcp = 1;
    p->sock = socket(AF_INET, SOCK_STREAM, 0);
    if (p->sock == INVALID_SOCKET) goto fail;
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons((unsigned short)n);
    if (connect(p->sock, (struct sockaddr *)&addr, sizeof addr)) goto fail;
#ifdef _WIN32
    DWORD ms = 5000;
    if (setsockopt(p->sock, SOL_SOCKET, SO_RCVTIMEO, (const char *)&ms, sizeof ms)
     || setsockopt(p->sock, SOL_SOCKET, SO_SNDTIMEO, (const char *)&ms, sizeof ms)) goto fail;
#elif defined(SO_NOSIGPIPE)
    int yes = 1;
    if (setsockopt(p->sock, SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes)) goto fail;
#endif
    return p;
fail:
    port_close(p);
    return NULL;
}

static int transfer(Port *p, void *buf, size_t n, int writing) {
    if (n > INT_MAX) return -1;
#ifdef _WIN32
    if (p->tcp) {
        int rc = writing ? send(p->sock, buf, (int)n, 0) : recv(p->sock, buf, (int)n, 0);
        return rc == SOCKET_ERROR && WSAGetLastError() == WSAETIMEDOUT ? 0 : rc;
    }
    DWORD count;
    BOOL ok = writing ? WriteFile(p->com, buf, (DWORD)n, &count, NULL)
                      : ReadFile(p->com, buf, (DWORD)n, &count, NULL);
    return ok ? (int)count : -1;
#else
    int fd = p->tcp ? p->sock : p->com;
    struct pollfd event = {fd, writing ? POLLOUT : POLLIN, 0};
    for (;;) {
        int ready = poll(&event, 1, 5000);
        if (ready < 0 && errno == EINTR) continue;
        if (ready <= 0) return ready;
        ssize_t rc;
#ifdef MSG_NOSIGNAL
        if (writing && p->tcp) rc = send(fd, buf, n, MSG_NOSIGNAL);
        else
#endif
        rc = writing ? write(fd, buf, n) : read(fd, buf, n);
        if (rc < 0 && errno == EINTR) continue;
        return (int)rc;
    }
#endif
}

int port_read(Port *p, void *buf, size_t n) { return transfer(p, buf, n, 0); }
int port_write(Port *p, const void *buf, size_t n) { return transfer(p, (void *)buf, n, 1); }
