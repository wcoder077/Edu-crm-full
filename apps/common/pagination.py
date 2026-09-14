from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    """Project-wide pagination.

    Reason: an unpaginated list endpoint is both a performance problem and a
    data-exposure problem — one request could dump every student in the
    center. `max_page_size` caps what a client can ask for.
    """

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
