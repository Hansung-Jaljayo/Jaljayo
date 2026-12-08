// 11/26 보드 NPU 대화 모델(마음AI 양자화 묶음)을 한 번만 불러 두고 문장을 계속 받는 작은 프로그램.
// libGenie.so를 dlopen으로 부르므로 퀄컴 SDK 헤더 없이 빌드한다.
// 사용: genie_server <genie_config.json>  (작업 폴더는 묶음 폴더)
// 표준 입력 한 줄 = 모델 입력 하나. 출력: 대답 글 뒤에 "\n<<END>>\n". 시작이 끝나면 "<<READY>>" 한 줄.
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef void* H;
typedef int (*cfg_fn)(const char*, H*);
typedef int (*create_fn)(H, H*);
typedef void (*cb_t)(const char*, int, const void*);
typedef int (*query_fn)(H, const char*, int, cb_t, const void*);
typedef int (*reset_fn)(H);

static void on_text(const char* s, int code, const void* u) {
    (void)code; (void)u;
    if (s) fputs(s, stdout);
}

static char* read_file(const char* p) {
    FILE* f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    char* b = malloc(n + 1); if (fread(b, 1, n, f) != (size_t)n) { fclose(f); free(b); return NULL; }
    b[n] = 0; fclose(f); return b;
}

int main(int argc, char** argv) {
    if (argc < 2) { fprintf(stderr, "설정 파일이 필요해요\n"); return 2; }
    void* lib = dlopen("libGenie.so", RTLD_NOW | RTLD_GLOBAL);
    if (!lib) { fprintf(stderr, "libGenie.so를 못 열었어요: %s\n", dlerror()); return 3; }
    cfg_fn cfg = (cfg_fn)dlsym(lib, "GenieDialogConfig_createFromJson");
    create_fn create = (create_fn)dlsym(lib, "GenieDialog_create");
    query_fn query = (query_fn)dlsym(lib, "GenieDialog_query");
    reset_fn reset = (reset_fn)dlsym(lib, "GenieDialog_reset");
    if (!cfg || !create || !query || !reset) { fprintf(stderr, "Genie 함수를 못 찾았어요\n"); return 4; }
    char* json = read_file(argv[1]); if (!json) { fprintf(stderr, "설정 파일을 못 읽었어요\n"); return 5; }
    H c = NULL, d = NULL; int st;
    if ((st = cfg(json, &c)) != 0) { fprintf(stderr, "설정 실패 %d\n", st); return 6; }
    if ((st = create(c, &d)) != 0) { fprintf(stderr, "모델 불러오기 실패 %d\n", st); return 7; }
    printf("<<READY>>\n"); fflush(stdout);
    static char line[16384];
    while (fgets(line, sizeof line, stdin)) {
        size_t n = strlen(line); while (n && (line[n-1] == '\n' || line[n-1] == '\r')) line[--n] = 0;
        if (!n) continue;
        st = query(d, line, 0 /* COMPLETE */, on_text, NULL);
        if (st != 0) fprintf(stderr, "질문 실패 %d\n", st);
        printf("\n<<END>>\n"); fflush(stdout);
        reset(d);   // 문장마다 앞 대화를 지운다(보드는 매번 [상태]·[앞 질문]·[앞 대답]을 입력에 넣음)
    }
    return 0;
}
