// Local JSON bridge. No book passages or learner questions are written to disk.
import Foundation
import FoundationModels

@Generable
struct Draft {
    @Guide(description: "A short plain-language answer to the question using only the passage. Leave empty when unsupported.")
    var explanation: String
    @Guide(description: "An exact substring copied from the supplied passage that supports the whole answer.")
    var evidence: String
}

@Generable
struct Lookup {
    @Guide(description: "Two to five subject terms useful for retrieving the passage. Empty for an unrelated or unclear question.")
    var query: String
}

@Generable
struct Review {
    @Guide(description: "True only when every factual statement follows from the passage, including all qualifiers.")
    var supported: Bool
    @Guide(description: "True only if the answer addresses the learner's request and contains no field advice.")
    var relevant: Bool
}

func respond() async throws {
    guard SystemLanguageModel.default.availability == .available else { exit(2) }
    let action = CommandLine.arguments.last
    if action == "available" { return }
    let input = FileHandle.standardInput.readDataToEndOfFile()
    guard let request = try JSONSerialization.jsonObject(with: input) as? [String:String],
          let rules = request["instructions"], let data = request["data"] else { exit(3) }
    let session = LanguageModelSession(instructions: rules)
    let options = GenerationOptions(sampling: .greedy)
    let json: [String:Any]
    if action == "lookup" {
        let res = try await session.respond(to: data, generating: Lookup.self, options: options).content
        json = ["query": res.query]
    } else if action == "review" {
        let res = try await session.respond(to: data, generating: Review.self, options: options).content
        json = ["supported": res.supported, "relevant": res.relevant]
    } else {
        let res = try await session.respond(to: data, generating: Draft.self, options: options).content
        json = ["explanation": res.explanation, "evidence": res.evidence]
    }
    FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: json))
}
do { try await respond() } catch { exit(1) }
