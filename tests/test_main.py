from pdf2index import __main__ as main


def test_get_index_dictionary_per_book():
    pass


def test_main():
    main.main(
        ["book1.pdf", "book2.pdf"],
        out="test_index.txt",
        password="testpassword",
    )
