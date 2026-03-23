import markdown as markdown_lib


class Slimdown:
    def convert(self, content):
        return markdown_lib.markdown(content or "")


slimdown = Slimdown()
