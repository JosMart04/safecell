/* A separate snapshot lives in each open control block. */
#include <stdlib.h>
#include <sys/iofunc.h>
#include "sc_format.h"

typedef struct {
    iofunc_ocb_t base;
    char data[1536];
    int length;
} snapshot_t;

static int coid;

static iofunc_ocb_t *allocate(resmgr_context_t *ctp, iofunc_attr_t *attr)
{
    (void)ctp;
    (void)attr;
    return calloc(1, sizeof(snapshot_t));
}

static void release(iofunc_ocb_t *ocb)
{
    free(ocb);
}

static int read_snapshot(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *vocb)
{
    snapshot_t *s = (snapshot_t *)vocb;
    int e = iofunc_read_verify(ctp, msg, &s->base, NULL);
    if (e != EOK) return e;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    if (!s->length) {
        status_t st;
        if (ask(coid, request(STATUS), &st)) {
            s->length = snprintf(s->data, sizeof s->data,
                "{\"supervisor\":\"UNRESPONSIVE\",\"permit\":\"UNKNOWN\"}\n");
        } else {
            s->length = format(s->data, sizeof s->data, &st, NULL);
        }
    }
    if (s->length < 0 || (size_t)s->length >= sizeof s->data || s->base.offset < 0) return EIO;
    size_t n = s->base.offset < s->length ? (size_t)(s->length - s->base.offset) : 0;
    if (n > msg->i.nbytes) n = msg->i.nbytes;
    _IO_SET_READ_NBYTES(ctp, n);
    if (!n) return _RESMGR_NPARTS(0);
    SETIOV(ctp->iov, s->data + s->base.offset, n);
    s->base.offset += n;
    return _RESMGR_NPARTS(1);
}

int main(void)
{
    coid = name_open(SC_NAME, 0);
    if (coid == -1) return 3;
    dispatch_t *dpp = dispatch_create();
    if (!dpp) return 1;
    resmgr_connect_funcs_t connect;
    resmgr_io_funcs_t io;
    iofunc_funcs_t funcs = {.nfuncs = _IOFUNC_NFUNCS, .ocb_calloc = allocate, .ocb_free = release};
    iofunc_mount_t mount = {.funcs = &funcs};
    iofunc_attr_t attr;
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect, _RESMGR_IO_NFUNCS, &io);
    io.read = read_snapshot;
    iofunc_attr_init(&attr, S_IFREG | 0444, NULL, NULL);
    attr.mount = &mount;
    resmgr_attr_t opts = {.nparts_max = 1, .msg_max_size = 2048};
    if (resmgr_attach(dpp, &opts, SC_STATUS_PATH, _FTYPE_ANY, 0, &connect, &io, &attr) == -1) {
        perror("resmgr_attach");
        return 1;
    }
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    while (ctp && (ctp = dispatch_block(ctp))) dispatch_handler(ctp);
    return 1;
}
