/*
 * mem.c —— 经历文档的记忆模块（C99，无第三方依赖）
 *
 * 数据格式（每行一条，竖线分隔，正文最后且不含 '|'）：
 *   id|date|source|type|tags|sensitivity|text
 *
 * 结构：双向链表按时间串起条目；标签倒排索引 = 数组 + 链表。
 * 输出：JSON（供 Python 直接 json.loads）。
 *
 * 用法：
 *   mem list  <file>
 *   mem find  <file> <tag>
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LINE_MAX_LEN 8192
#define BUCKETS 64

#ifdef _WIN32
#include <windows.h>
/* 终端把中文参数按 ANSI 代码页传进来，而文件是 UTF-8，这里补一次转换。 */
static char *acp_to_utf8(const char *s)
{
    int wlen = MultiByteToWideChar(CP_ACP, 0, s, -1, NULL, 0);
    if (wlen <= 0) {
        return NULL;
    }
    wchar_t *w = (wchar_t *)malloc(sizeof(wchar_t) * (size_t)wlen);
    if (!w) {
        return NULL;
    }
    MultiByteToWideChar(CP_ACP, 0, s, -1, w, wlen);
    int len = WideCharToMultiByte(CP_UTF8, 0, w, -1, NULL, 0, NULL, NULL);
    char *u = NULL;
    if (len > 0) {
        u = (char *)malloc((size_t)len);
        if (u) {
            WideCharToMultiByte(CP_UTF8, 0, w, -1, u, len, NULL, NULL);
        }
    }
    free(w);
    return u;
}
#endif

typedef struct Entry {
    int id;
    char *date;
    char *source;
    char *type;
    char *tags;
    char *sensitivity;
    char *tier;
    char *text;
    struct Entry *prev;
    struct Entry *next;
} Entry;

typedef struct IdNode {
    int id;
    struct IdNode *next;
} IdNode;

typedef struct TagBucket {
    char *tag;
    IdNode *ids;
    struct TagBucket *next;
} TagBucket;

static TagBucket *buckets[BUCKETS];

static char *dup_str(const char *s)
{
    size_t n = strlen(s) + 1;
    char *d = (char *)malloc(n);
    if (!d) {
        fprintf(stderr, "out of memory\n");
        exit(2);
    }
    memcpy(d, s, n);
    return d;
}

static unsigned hash_tag(const char *s)
{
    unsigned h = 5381u;
    while (*s) {
        h = h * 33u + (unsigned char)*s;
        s++;
    }
    return h % BUCKETS;
}

static void index_entry(Entry *e)
{
    char *copy = dup_str(e->tags);
    char *save = NULL;
    char *tag = strtok_r(copy, ",", &save);
    while (tag) {
        unsigned h = hash_tag(tag);
        TagBucket *b = buckets[h];
        while (b && strcmp(b->tag, tag) != 0) {
            b = b->next;
        }
        if (!b) {
            b = (TagBucket *)calloc(1, sizeof(*b));
            if (!b) {
                fprintf(stderr, "out of memory\n");
                exit(2);
            }
            b->tag = dup_str(tag);
            b->next = buckets[h];
            buckets[h] = b;
        }
        IdNode *node = (IdNode *)calloc(1, sizeof(*node));
        if (!node) {
            fprintf(stderr, "out of memory\n");
            exit(2);
        }
        node->id = e->id;
        node->next = b->ids;
        b->ids = node;
        tag = strtok_r(NULL, ",", &save);
    }
    free(copy);
}

static Entry *parse_line(char *line)
{
    char *fields[8];
    int n = 0;
    char *p = line;

    while (n < 7) {
        char *bar = strchr(p, '|');
        if (!bar) {
            return NULL;
        }
        *bar = '\0';
        fields[n++] = p;
        p = bar + 1;
    }
    fields[7] = p;

    size_t len = strlen(fields[7]);
    while (len > 0 && (fields[7][len - 1] == '\n' || fields[7][len - 1] == '\r')) {
        fields[7][--len] = '\0';
    }
    if (fields[7][0] == '\0') {
        return NULL;
    }

    Entry *e = (Entry *)calloc(1, sizeof(*e));
    if (!e) {
        fprintf(stderr, "out of memory\n");
        exit(2);
    }
    e->id = atoi(fields[0]);
    e->date = dup_str(fields[1]);
    e->source = dup_str(fields[2]);
    e->type = dup_str(fields[3]);
    e->tags = dup_str(fields[4]);
    e->sensitivity = dup_str(fields[5]);
    e->tier = dup_str(fields[6]);
    e->text = dup_str(fields[7]);
    return e;
}

static void json_str(const char *s)
{
    putchar('"');
    for (; *s; s++) {
        switch (*s) {
        case '"':  fputs("\\\"", stdout); break;
        case '\\': fputs("\\\\", stdout); break;
        case '\n': fputs("\\n", stdout); break;
        case '\r': fputs("\\r", stdout); break;
        case '\t': fputs("\\t", stdout); break;
        default:   putchar(*s);
        }
    }
    putchar('"');
}

static void print_tags(const char *tags)
{
    char *copy = dup_str(tags);
    char *save = NULL;
    int first = 1;
    putchar('[');
    for (char *t = strtok_r(copy, ",", &save); t; t = strtok_r(NULL, ",", &save)) {
        if (!first) {
            putchar(',');
        }
        json_str(t);
        first = 0;
    }
    putchar(']');
    free(copy);
}

static void print_entry(const Entry *e)
{
    printf("{\"id\":%d,\"date\":", e->id);
    json_str(e->date);
    fputs(",\"source\":", stdout);
    json_str(e->source);
    fputs(",\"type\":", stdout);
    json_str(e->type);
    fputs(",\"tags\":", stdout);
    print_tags(e->tags);
    fputs(",\"sensitivity\":", stdout);
    json_str(e->sensitivity);
    fputs(",\"tier\":", stdout);
    json_str(e->tier);
    fputs(",\"text\":", stdout);
    json_str(e->text);
    putchar('}');
}

static void print_matches(Entry *head, TagBucket *bucket)
{
    int first = 1;
    putchar('[');
    for (IdNode *n = bucket->ids; n; n = n->next) {
        for (Entry *e = head; e; e = e->next) {
            if (e->id == n->id) {
                if (!first) {
                    putchar(',');
                }
                print_entry(e);
                first = 0;
                break;
            }
        }
    }
    putchar(']');
}

static void print_all(Entry *head)
{
    int first = 1;
    putchar('[');
    for (Entry *e = head; e; e = e->next) {
        if (!first) {
            putchar(',');
        }
        print_entry(e);
        first = 0;
    }
    putchar(']');
}

static int category_count(Entry *head, const char *category)
{
    int n = 0;
    for (Entry *e = head; e; e = e->next) {
        if (strcmp(e->type, category) == 0) {
            n++;
        }
    }
    return n;
}

static void print_category(Entry *head, const char *category)
{
    int first = 1;
    putchar('[');
    for (Entry *e = head; e; e = e->next) {
        if (strcmp(e->type, category) != 0) {
            continue;
        }
        if (!first) {
            putchar(',');
        }
        print_entry(e);
        first = 0;
    }
    putchar(']');
}

static TagBucket *lookup_tag(const char *tag)
{
    TagBucket *b = buckets[hash_tag(tag)];
    while (b && strcmp(b->tag, tag) != 0) {
        b = b->next;
    }
    return b;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        fprintf(stderr, "usage: mem <list|find> <file> [tag]\n");
        return 1;
    }

    const char *cmd = argv[1];
    const char *path = argv[2];
    FILE *fp = fopen(path, "r");
    if (!fp) {
        fprintf(stderr, "cannot open %s\n", path);
        return 1;
    }

    Entry *head = NULL;
    Entry *tail = NULL;
    char line[LINE_MAX_LEN];
    while (fgets(line, sizeof(line), fp)) {
        Entry *e = parse_line(line);
        if (!e) {
            continue;
        }
        e->prev = tail;
        if (tail) {
            tail->next = e;
        } else {
            head = e;
        }
        tail = e;
        index_entry(e);
    }
    fclose(fp);

    if (strcmp(cmd, "list") == 0) {
        print_all(head);
        putchar('\n');
        return 0;
    }
    if (strcmp(cmd, "find") == 0 && argc >= 4) {
        TagBucket *b = lookup_tag(argv[3]);
        if (!b) {
#ifdef _WIN32
            char *utf8 = acp_to_utf8(argv[3]);
            if (utf8) {
                b = lookup_tag(utf8);
                free(utf8);
            }
#endif
        }
        if (!b) {
            fputs("[]\n", stdout);
            return 0;
        }
        print_matches(head, b);
        putchar('\n');
        return 0;
    }
    if (strcmp(cmd, "cat") == 0 && argc >= 4) {
        const char *category = argv[3];
        if (category_count(head, category) == 0) {
#ifdef _WIN32
            char *utf8 = acp_to_utf8(category);
            if (utf8) {
                category = utf8;
            }
#endif
        }
        print_category(head, category);
        putchar('\n');
        return 0;
    }

    fprintf(stderr, "unknown command: %s\n", cmd);
    return 1;
}
